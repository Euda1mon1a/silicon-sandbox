"""SiliconSandbox Python SDK — clean interface for sandboxed execution."""

from sandbox_engine import __version__ as __version__

from .client import Sandbox, Session

__all__ = ["Sandbox", "Session"]
