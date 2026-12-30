from __future__ import annotations

from erp_integral_mcp.config import Settings, get_settings
from erp_integral_mcp.erp.client import ErpClient


class AppContext:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.client = ErpClient(settings)


def get_context() -> AppContext:
    return AppContext(get_settings())
