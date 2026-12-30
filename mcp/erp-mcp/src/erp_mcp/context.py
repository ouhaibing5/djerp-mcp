from __future__ import annotations

from dataclasses import dataclass

from erp_mcp.config import Settings, get_settings
from erp_mcp.erp.client import ErpClient
from erp_mcp.property.db.repository import Repository
from erp_mcp.property.db.schema import open_database


@dataclass
class AppContext:
    settings: Settings
    repo: Repository
    client: ErpClient


_repo: Repository | None = None


def get_repo() -> Repository:
    global _repo
    if _repo is None:
        _repo = Repository(open_database())
    return _repo


def get_context() -> AppContext:
    settings = get_settings()
    return AppContext(settings=settings, repo=get_repo(), client=ErpClient(settings))


def reset_context() -> None:
    global _repo
    _repo = None
