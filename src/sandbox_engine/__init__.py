"""SiliconSandbox Engine — Three-tier execution isolation for AI agents."""

from importlib.metadata import PackageNotFoundError, version


def _package_version() -> str:
    try:
        return version("silicon-sandbox")
    except PackageNotFoundError:
        # A checkout used directly via PYTHONPATH=src has no installed metadata.
        import tomllib
        from pathlib import Path

        manifest = Path(__file__).resolve().parents[2] / "pyproject.toml"
        if not manifest.is_file():
            raise
        with manifest.open("rb") as stream:
            project = tomllib.load(stream)["project"]
        if project["name"] != "silicon-sandbox":
            raise
        return project["version"]


__version__ = _package_version()
