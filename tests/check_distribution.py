"""Run with an isolated installation. No live server, engine job or VM is needed."""

from contextlib import redirect_stdout
from importlib import metadata, util
from io import StringIO
import sys
import unittest
from unittest.mock import patch

import httpx

import sandbox_engine
from sandbox_engine import cli, server
from sandbox_engine.models import HealthResponse
import silicon_sandbox


class DistributionTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.dist = metadata.distribution("silicon-sandbox")

    def test_module_versions(self):
        self.assertEqual(silicon_sandbox.__version__, self.dist.version)
        self.assertEqual(sandbox_engine.__version__, self.dist.version)
        self.assertEqual(HealthResponse().version, self.dist.version)

    async def test_service_metadata(self):
        transport = httpx.ASGITransport(app=server.app)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            health = await client.get("/health")
            schema = await client.get("/openapi.json")
        self.assertEqual(health.json()["version"], self.dist.version)
        self.assertEqual(schema.json()["info"]["version"], self.dist.version)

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
            from silicon_sandbox_mcp import server as mcp_server

            with patch.object(mcp_server, "main") as start:
                cli.mcp_main()
                start.assert_called_once_with()


if __name__ == "__main__":
    unittest.main()
