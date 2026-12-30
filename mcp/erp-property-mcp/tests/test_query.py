from __future__ import annotations

import json

import pytest

from erp_property_mcp.config import Settings
from erp_property_mcp.db.repository import Repository, SyncLogRow
from erp_property_mcp.db.schema import open_database
from erp_property_mcp.mappers import today_shanghai, utc_now_iso
from erp_property_mcp.services.query import search_listings


class NoSyncClient:
    async def list_status(self, body):  # noqa: ANN001
        raise AssertionError("should not call remote when cache exists")

    async def list_index_data(self, body):  # noqa: ANN001
        raise AssertionError("should not call remote when cache exists")

    async def get_deal_list(self, body):  # noqa: ANN001
        raise AssertionError("should not call remote when cache exists")


from conftest import EXAMPLE_ERP_ENV


@pytest.fixture
def settings() -> Settings:
    return Settings(**EXAMPLE_ERP_ENV)


@pytest.fixture
def repo_with_data(settings: Settings, tmp_path) -> Repository:
    conn = open_database(tmp_path / "q.db")
    repo = Repository(conn)
    biz = today_shanghai()
    repo.upsert_sync_log(
        SyncLogRow(
            id=None,
            biz_date=biz,
            scope_key=settings.scope_key,
            listing_scope="sale",
            record_count=1,
            page_count=1,
            status="success",
            started_at=utc_now_iso(),
            finished_at=utc_now_iso(),
            error_msg=None,
        )
    )
    repo.upsert_listings_batch(
        [{"id": "abc", "number": "P099999", "price": 1000000, "listingTypeEng": "SALE"}],
        scope_key=settings.scope_key,
        synced_date=biz,
    )
    return repo


@pytest.mark.asyncio
async def test_search_by_number(
    settings: Settings, repo_with_data: Repository
) -> None:
    result = await search_listings(
        settings=settings,
        repo=repo_with_data,
        client=NoSyncClient(),  # type: ignore[arg-type]
        number="P099999",
        auto_sync=True,
    )
    assert result["ok"] is True
    assert result["recordCount"] == 1
    assert result["items"][0]["number"] == "P099999"
