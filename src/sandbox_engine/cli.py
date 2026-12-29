"""Check package versions before loading either service."""

import argparse

from . import __version__


def _parse_args(command: str) -> None:
    parser = argparse.ArgumentParser(prog=command)
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.parse_args()


def main() -> None:
    _parse_args("silicon-sandbox")
    from .server import main as run

    run()


def mcp_main() -> None:
    _parse_args("silicon-sandbox-mcp")
    try:
        from silicon_sandbox_mcp.server import main as run
    except ModuleNotFoundError as exc:
        if exc.name != "mcp":
            raise
        raise SystemExit("Install 'silicon-sandbox[mcp]' to start the MCP server.") from None

    run()
