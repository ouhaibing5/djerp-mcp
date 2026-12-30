"""MCP 启动：默认 Streamable HTTP，WorkBuddy 本地连接器可改回 stdio。"""

from __future__ import annotations

import os
import threading
import time
from collections.abc import Awaitable, Callable
from contextvars import ContextVar, Token
from typing import Any

from mcp.server.mcpserver import MCPServer

RequestHeaders = dict[str, str]
_request_headers: ContextVar[RequestHeaders | None] = ContextVar(
    "erp_mcp_request_headers",
    default=None,
)


def set_request_headers(headers: RequestHeaders | None) -> Token:
    return _request_headers.set(headers)


def reset_request_headers(token: Token) -> None:
    _request_headers.reset(token)


def get_request_headers() -> RequestHeaders | None:
    return _request_headers.get()


class CaptureHeadersApp:
    """把当前 HTTP 请求头放进 ContextVar，供工具按租户取 ERP 凭证。"""

    def __init__(self, app: Callable[..., Awaitable[Any]]) -> None:
        self.app = app

    async def __call__(self, scope: dict[str, Any], receive: Any, send: Any) -> None:
        if scope.get("type") != "http":
            await self.app(scope, receive, send)
            return
        headers = {
            key.decode("latin1").lower(): value.decode("latin1")
            for key, value in scope.get("headers") or []
        }
        token = set_request_headers(headers)
        try:
            await self.app(scope, receive, send)
        finally:
            reset_request_headers(token)


def _purge_property_cache() -> None:
    from erp_mcp.property.services.cleanup import purge_stale_cache

    try:
        purge_stale_cache()
    except Exception:  # noqa: BLE001
        pass


def _start_cleanup_loop() -> None:
    from erp_mcp.config import cache_clean_interval_seconds

    interval = cache_clean_interval_seconds()

    def _loop() -> None:
        while True:
            time.sleep(interval)
            _purge_property_cache()

    thread = threading.Thread(target=_loop, name="erp-property-cache-clean", daemon=True)
    thread.start()


def run_mcp(mcp: MCPServer, *, default_port: int = 8765) -> None:
    _purge_property_cache()
    transport = (os.getenv("MCP_TRANSPORT") or "streamable-http").strip().lower()
    if transport == "stdio":
        mcp.run(transport="stdio")
        return
    if transport not in {"streamable-http", "streamablehttp", "http"}:
        raise ValueError("MCP_TRANSPORT 仅支持 streamable-http 或 stdio")

    import anyio
    import uvicorn

    host = os.getenv("MCP_HOST") or "127.0.0.1"
    port = int(os.getenv("MCP_PORT") or default_port)
    path = os.getenv("MCP_PATH") or "/mcp"
    _start_cleanup_loop()

    async def _serve() -> None:
        app = mcp.streamable_http_app(
            streamable_http_path=path,
            json_response=True,
            stateless_http=True,
            host=host,
        )
        config = uvicorn.Config(
            CaptureHeadersApp(app),
            host=host,
            port=port,
            log_level="info",
        )
        await uvicorn.Server(config).serve()

    anyio.run(_serve)
