from __future__ import annotations

from typing import Any

import pytest

from erp_property_mcp.config import LISTING_SCOPE_SALE, Settings
from erp_property_mcp.db.repository import Repository
from erp_property_mcp.db.schema import open_database
from erp_property_mcp.erp.client import ErpClient
from erp_property_mcp.services.sync import build_list_request_body, sync_listings


class FakeErpClient:
    def __init__(self, pages: list[list[dict[str, Any]]]) -> None:
        self.pages = pages
        self.calls = 0
        self.deal_calls = 0

    async def list_status(self, body: dict[str, Any]) -> dict[str, Any]:
        return {
            "resultType": 1,
            "data": {"statusCount": {"SALECOUNT": sum(len(p) for p in self.pages)}},
        }

    async def list_index_data(self, body: dict[str, Any]) -> dict[str, Any]:
        page = body["currentPage"] - 1
        items = self.pages[page] if page < len(self.pages) else []
        self.calls += 1
        return {
            "resultType": 1,
            "data": {
                "items": items,
                "pageCount": len(self.pages),
                "recordCount": sum(len(p) for p in self.pages),
                "currentPage": body["currentPage"],
            },
        }

    async def get_deal_list(self, body: dict[str, Any]) -> dict[str, Any]:
        self.deal_calls += 1
        return {
            "resultType": 1,
            "data": {
                "items": [],
                "pageCount": 1,
                "recordCount": 0,
                "currentPage": 1,
            },
        }


from conftest import EXAMPLE_ERP_ENV


@pytest.fixture
def settings() -> Settings:
    return Settings(**EXAMPLE_ERP_ENV)


@pytest.fixture
def repo(tmp_path) -> Repository:
    db = tmp_path / "test.db"
    conn = open_database(db)
    return Repository(conn)


@pytest.mark.asyncio
async def test_sync_skips_when_today_success(settings: Settings, repo: Repository) -> None:
    from erp_property_mcp.db.repository import SyncLogRow
    from erp_property_mcp.mappers import today_shanghai, utc_now_iso

    biz = today_shanghai()
    for scope in (LISTING_SCOPE_SALE, "deal"):
        repo.upsert_sync_log(
            SyncLogRow(
                id=None,
                biz_date=biz,
                scope_key=settings.scope_key,
                listing_scope=scope,
                record_count=10,
                page_count=1,
                status="success",
                started_at=utc_now_iso(),
                finished_at=utc_now_iso(),
                error_msg=None,
            )
        )
    client = FakeErpClient(pages=[[{"id": "1", "number": "P001"}]])
    result = await sync_listings(
        settings=settings, repo=repo, client=client, force=False, biz_date=biz
    )
    assert result["skipped"] is True
    assert client.calls == 0
    assert client.deal_calls == 0


@pytest.mark.asyncio
async def test_sync_paginates_and_upserts(settings: Settings, repo: Repository) -> None:
    pages = [
        [{"id": "1", "number": "P001", "listingTypeEng": "SALE"}],
        [{"id": "2", "number": "P002", "listingTypeEng": "RENT_SALE"}],
    ]
    client = FakeErpClient(pages=pages)
    result = await sync_listings(settings=settings, repo=repo, client=client, force=True)
    assert result["ok"] is True
    assert result["recordCount"] == 2
    assert client.calls == 2
    assert repo.count_listings(settings.scope_key, result["bizDate"]) == 2


def test_build_list_request_body() -> None:
    body = build_list_request_body(current_page=2, page_size=100)
    assert body["currentPage"] == 2
    assert body["listingTypeKey"] == "sale"
    assert "SALE" in body["listingType"]
