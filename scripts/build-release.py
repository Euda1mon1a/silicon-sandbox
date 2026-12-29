"""Build a clean Python release from tracked files, without host ownership data."""
from __future__ import annotations

import argparse
import gzip
import hashlib
import os
import shutil
import subprocess
import tarfile
import tempfile
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EPOCH = 315532800  # Earliest date in the wheel ZIP format.


def inventory(archive: Path, *, check_owners: bool = False) -> dict[str, str]:
    contents = {}
    with tarfile.open(archive, "r:gz") as src:
        for item in src:
            if check_owners and (item.uid or item.gid or item.uname or item.gname):
                raise ValueError("Source archive contains local owner information")
            if item.isdir():
                continue
            if not item.isfile() or item.name in contents:
                raise ValueError(f"Unexpected archive member {item.name}")
            with src.extractfile(item) as data:
                contents[item.name] = hashlib.file_digest(data, "sha256").hexdigest()
    return contents


def portable_archive(original: Path, destination: Path) -> None:
    """Keep file bytes unchanged while dropping build-machine metadata."""
    before = inventory(original)
    if not before:
        raise ValueError("Empty source distribution")
    with tarfile.open(original, "r:gz") as src, destination.open("xb") as out:
        with gzip.GzipFile(filename="", fileobj=out, mode="wb", mtime=EPOCH) as gz:
            with tarfile.open(mode="w", fileobj=gz) as dst:
                for item in src:
                    if Path(item.name).is_absolute() or ".." in Path(item.name).parts:
                        raise ValueError("Unexpected path in source distribution")
                    mode = 0o755 if item.isdir() or item.mode & 0o111 else 0o644
                    clean = item.replace(uid=0, gid=0, uname="", gname="", mtime=EPOCH, mode=mode)
                    clean.pax_headers = {}
                    if item.isdir():
                        dst.addfile(clean)
                    else:
                        with src.extractfile(item) as data:
                            dst.addfile(clean, data)
    if inventory(destination, check_owners=True) != before:
        raise ValueError("Archive contents changed during normalization")


def build(output: Path) -> None:
    """Build the wheel from the exact source archive that will be published."""
    if output.exists():
        raise FileExistsError("Choose a new output directory")
    with tempfile.TemporaryDirectory(prefix="release-") as scratch:
        work = Path(scratch)
        source = work / "source"
        source.mkdir()
        with (work / "tree.tar").open("wb") as tree:
            subprocess.run(["git", "archive", "HEAD"], cwd=ROOT, stdout=tree, check=True)
        with tarfile.open(work / "tree.tar") as tree:
            tree.extractall(source, filter="data")
        with (source / "pyproject.toml").open("rb") as manifest:
            version = tomllib.load(manifest)["project"]["version"]
        base = f"silicon_sandbox-{version}"
        env = dict(os.environ, SOURCE_DATE_EPOCH=str(EPOCH))
        # Wheel entries inherit the building process file mode on POSIX.
        command = ["uv", "build", "--no-sources", "--no-create-gitignore"]
        subprocess.run([*command, "--sdist", "-o", work / "raw"], cwd=source,
                       env=env, check=True, umask=0o022)
        dist = work / "dist"
        dist.mkdir()
        name = f"{base}.tar.gz"
        portable_archive(work / "raw" / name, dist / name)
        subprocess.run([*command, "--wheel", dist / name, "-o", dist], cwd=work,
                       env=env, check=True, umask=0o022)
        if set(dist.iterdir()) != {dist / name, dist / f"{base}-py3-none-any.whl"}:
            raise ValueError("Expected one wheel and one source archive")
        shutil.copytree(dist, output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path, help="New output directory for HEAD")
    build(parser.parse_args().destination.resolve())
