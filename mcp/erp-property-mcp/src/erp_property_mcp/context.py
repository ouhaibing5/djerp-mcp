from __future__ import annotations

from dataclasses import dataclass

from erp_property_mcp.config import Settings, get_settings
from erp_property_mcp.db.repository import Repository
from erp_property_mcp.db.schema import open_database
from erp_property_mcp.erp.client import ErpClient


@dataclass
class AppContext:
    settings: Settings
    repo: Repository
    client: ErpClient


_context: AppContext | None = None


def get_context() -> AppContext:
    global _context
    if _context is None:
        settings = get_settings()
        conn = open_database()
        repo = Repository(conn)
        client = ErpClient(settings)
        _context = AppContext(settings=settings, repo=repo, client=client)
    return _context


def reset_context() -> None:
    global _context
    _context = None
