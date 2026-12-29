"""Run with an isolated installation. No live server, engine job or VM is needed."""

from contextlib import redirect_stdout
from importlib import metadata, util
from io import StringIO
import sys
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

import sandbox_engine
from sandbox_engine import cli, server
from sandbox_engine.models import HealthResponse
import silicon_sandbox


class DistributionTests(unittest.TestCase):
    def setUp(self):
        self.dist = metadata.distribution("silicon-sandbox")

    def test_module_versions(self):
        self.assertEqual(silicon_sandbox.__version__, self.dist.version)
        self.assertEqual(sandbox_engine.__version__, self.dist.version)
        self.assertEqual(HealthResponse().version, self.dist.version)

    def test_service_metadata(self):
        # Exercise the HTTP routes in-process, without the lifespan startup.
        client = TestClient(server.app)
        self.addCleanup(client.close)
        self.assertEqual(client.get("/health").json()["version"], self.dist.version)
        self.assertEqual(client.get("/openapi.json").json()["info"]["version"], self.dist.version)

    def test_console_versions(self):
        entries = {ep.name: ep for ep in self.dist.entry_points if ep.group == "console_scripts"}
        for name in ("silicon-sandbox", "silicon-sandbox-mcp"):
            with self.subTest(name=name), patch.object(sys, "argv", [name, "--version"]):
                output = StringIO()
                with redirect_stdout(output), self.assertRaises(SystemExit) as stop:
                    entries[name].load()()
                self.assertEqual(stop.exception.code, 0)
                self.assertEqual(output.getvalue().strip(), f"{name} {self.dist.version}")

    def test_engine_dispatch(self):
        with patch.object(sys, "argv", ["silicon-sandbox"]), patch.object(server, "main") as start:
            cli.main()
            start.assert_called_once_with()

    def test_optional_mcp_dispatch(self):
        with patch.object(sys, "argv", ["silicon-sandbox-mcp"]):
            if util.find_spec("mcp") is None:
                with self.assertRaisesRegex(SystemExit, r"silicon-sandbox\[mcp\]"):
                    cli.mcp_main()
                return
            with patch("silicon_sandbox_mcp.server.main") as start:
                cli.mcp_main()
                start.assert_called_once_with()


if __name__ == "__main__":
    unittest.main()
