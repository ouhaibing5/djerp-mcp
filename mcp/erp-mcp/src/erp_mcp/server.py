from __future__ import annotations

from pathlib import Path

from dotenv import load_dotenv
from mcp.server.mcpserver import MCPServer

from erp_call_qc_mcp.server import register_tools as register_call_qc_tools
from erp_call_qc_mcp.transport import (
    reset_request_headers as reset_call_qc_headers,
    set_request_headers as set_call_qc_headers,
)
from erp_integral_mcp.server import register_tools as register_integral_tools
from erp_integral_mcp.transport import (
    reset_request_headers as reset_integral_headers,
    set_request_headers as set_integral_headers,
)

PACKAGE_ROOT = Path(__file__).resolve().parents[2]
MCP_ROOT = PACKAGE_ROOT.parent

load_dotenv(PACKAGE_ROOT / ".env")
load_dotenv(MCP_ROOT / "erp-call-qc-mcp" / ".env")
load_dotenv(MCP_ROOT / "erp-integral-mcp" / ".env")

mcp = MCPServer("erp")
register_call_qc_tools(mcp)
register_integral_tools(mcp)


class CaptureBothHeadersApp:
    """同一请求里同时写入通话质检与积分两个包的请求头上下文。"""

    def __init__(self, app) -> None:
        self.app = app

    async def __call__(self, scope, receive, send) -> None:
        if scope.get("type") != "http":
            await self.app(scope, receive, send)
            return
        headers = {
            key.decode("latin1").lower(): value.decode("latin1")
            for key, value in scope.get("headers") or []
        }
        token_qc = set_call_qc_headers(headers)
        token_integral = set_integral_headers(headers)
        try:
            await self.app(scope, receive, send)
        finally:
            reset_integral_headers(token_integral)
            reset_call_qc_headers(token_qc)


def run() -> None:
    import os

    transport = (os.getenv("MCP_TRANSPORT") or "streamable-http").strip().lower()
    if transport == "stdio":
        mcp.run(transport="stdio")
        return

    import anyio
    import uvicorn

    host = os.getenv("MCP_HOST") or "127.0.0.1"
    port = int(os.getenv("MCP_PORT") or "8765")
    path = os.getenv("MCP_PATH") or "/mcp"

    async def _serve() -> None:
        app = mcp.streamable_http_app(
            streamable_http_path=path,
            json_response=True,
            stateless_http=True,
            host=host,
        )
        config = uvicorn.Config(
            CaptureBothHeadersApp(app),
            host=host,
            port=port,
            log_level="info",
        )
        await uvicorn.Server(config).serve()

    anyio.run(_serve)
