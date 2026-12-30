"""成交同步脱敏与小区成交查询单测。"""

from __future__ import annotations

import json

import pytest

from erp_property_mcp.config import LISTING_SCOPE_DEAL, Settings
from erp_property_mcp.db.repository import Repository
from erp_property_mcp.db.schema import open_database
from erp_property_mcp.desensitize import MASK_PLACEHOLDER, mask_deal_room_fields
from erp_property_mcp.services.query import search_deals
from erp_property_mcp.services.sync import sync_listings

from conftest import EXAMPLE_ERP_ENV

SAMPLE_DEAL = {
    "id": "deal1",
    "number": "P000148",
    "gardenId": "garden-1",
    "gardenName": "保利中央公园",
    "buildName": "1号楼1单元",
    "roomNumber": "3203",
    "roomNumberStr": "3203",
    "buildRoomNumber": "1号楼1单元3203",
    "dealTime": "2026-09-03 00:00:00",
    "price": 1580000,
    "buildArea": "82.00",
    "dealPerson": {"name": "张三", "phone": "13800000000", "password": "x"},
}


class FakeErpClient:
    def __init__(self, deals: list[dict] | None = None) -> None:
        self.deals = deals or [SAMPLE_DEAL.copy()]
        self.deal_calls = 0

    async def list_status(self, body):  # noqa: ANN001
        return {"resultType": 1, "data": {"statusCount": {"SALECOUNT": 0}}}

    async def list_index_data(self, body):  # noqa: ANN001
        return {
            "resultType": 1,
            "data": {"items": [], "pageCount": 1, "recordCount": 0, "currentPage": 1},
        }

    async def get_deal_list(self, body):  # noqa: ANN001
        self.deal_calls += 1
        return {
            "resultType": 1,
            "data": {
                "items": self.deals,
                "pageCount": 1,
                "recordCount": len(self.deals),
                "currentPage": 1,
            },
        }


@pytest.fixture
def settings() -> Settings:
    return Settings(**EXAMPLE_ERP_ENV)


@pytest.fixture
def repo(tmp_path) -> Repository:
    return Repository(open_database(tmp_path / "deal.db"))


def test_mask_deal_room_fields_and_strip_phone() -> None:
    masked = mask_deal_room_fields(SAMPLE_DEAL)
    assert masked["buildName"] == MASK_PLACEHOLDER
    assert masked["roomNumber"] == MASK_PLACEHOLDER
    assert masked["roomNumberStr"] == MASK_PLACEHOLDER
    assert masked["buildRoomNumber"] == MASK_PLACEHOLDER
    assert "phone" not in (masked.get("dealPerson") or {})
    assert "password" not in (masked.get("dealPerson") or {})
    assert masked["gardenName"] == "保利中央公园"
    assert masked["price"] == 1580000


@pytest.mark.asyncio
async def test_sync_stores_masked_deals(settings: Settings, repo: Repository) -> None:
    client = FakeErpClient()
    result = await sync_listings(settings=settings, repo=repo, client=client, force=True)
    assert result["ok"] is True
    assert result["deals"]["ok"] is True
    assert result["dealRecordCount"] == 1
    assert client.deal_calls == 1

    rows, total = repo.search_deals(
        scope_key=settings.scope_key,
        synced_date=result["bizDate"],
        garden_name="保利",
        current_page=1,
        page_size=10,
    )
    assert total == 1
    stored = json.loads(rows[0].payload_json)
    assert stored["roomNumber"] == MASK_PLACEHOLDER
    assert stored["buildRoomNumber"] == MASK_PLACEHOLDER
    assert "phone" not in (stored.get("dealPerson") or {})


@pytest.mark.asyncio
async def test_search_deals_by_garden(settings: Settings, repo: Repository) -> None:
    client = FakeErpClient()
    await sync_listings(settings=settings, repo=repo, client=client, force=True)
    result = await search_deals(
        settings=settings,
        repo=repo,
        client=client,
        garden_name="保利中央公园",
        auto_sync=False,
    )
    assert result["ok"] is True
    assert result["recordCount"] == 1
    assert result["roomFieldsMasked"] is True
    item = result["items"][0]
    assert item["gardenName"] == "保利中央公园"
    assert item["roomNumber"] == MASK_PLACEHOLDER
    assert item["buildRoomNumber"] == MASK_PLACEHOLDER


@pytest.mark.asyncio
async def test_deal_skip_when_today_success(settings: Settings, repo: Repository) -> None:
    from erp_property_mcp.db.repository import SyncLogRow
    from erp_property_mcp.mappers import today_shanghai, utc_now_iso

    biz = today_shanghai()
    for scope in ("sale", LISTING_SCOPE_DEAL):
        repo.upsert_sync_log(
            SyncLogRow(
                id=None,
                biz_date=biz,
                scope_key=settings.scope_key,
                listing_scope=scope,
                record_count=1,
                page_count=1,
                status="success",
                started_at=utc_now_iso(),
                finished_at=utc_now_iso(),
                error_msg=None,
            )
        )
    client = FakeErpClient()
    result = await sync_listings(
        settings=settings, repo=repo, client=client, force=False, biz_date=biz
    )
    assert result["skipped"] is True
    assert client.deal_calls == 0


@pytest.mark.asyncio
async def test_search_deals_auto_sync_does_not_pull_listings(
    settings: Settings, repo: Repository
) -> None:
    """成交查询 auto_sync 只补成交，即使在售未同步也不拉 listIndexData。"""
    from erp_property_mcp.db.repository import SyncLogRow
    from erp_property_mcp.mappers import today_shanghai, utc_now_iso

    biz = today_shanghai()
    repo.upsert_sync_log(
        SyncLogRow(
            id=None,
            biz_date=biz,
            scope_key=settings.scope_key,
            listing_scope=LISTING_SCOPE_DEAL,
            record_count=1,
            page_count=1,
            status="success",
            started_at=utc_now_iso(),
            finished_at=utc_now_iso(),
            error_msg=None,
        )
    )
    repo.upsert_deals_batch(
        [mask_deal_room_fields(SAMPLE_DEAL)],
        scope_key=settings.scope_key,
        synced_date=biz,
    )

    class GuardClient(FakeErpClient):
        async def list_index_data(self, body):  # noqa: ANN001
            raise AssertionError("search_deals must not sync listings")

        async def list_status(self, body):  # noqa: ANN001
            raise AssertionError("search_deals must not sync listings")

    client = GuardClient(deals=[])
    result = await search_deals(
        settings=settings,
        repo=repo,
        client=client,
        garden_name="保利中央公园",
        auto_sync=True,
    )
    assert result["ok"] is True
    assert result["recordCount"] == 1
    assert client.deal_calls == 0


def test_recover_stale_running_log(settings: Settings, repo: Repository) -> None:
    from datetime import datetime, timedelta, timezone

    from erp_property_mcp.db.repository import SyncLogRow
    from erp_property_mcp.mappers import today_shanghai
    from erp_property_mcp.services.sync import recover_stale_running_log

    biz = today_shanghai()
    stale_started = (datetime.now(timezone.utc) - timedelta(minutes=20)).isoformat()
    repo.upsert_sync_log(
        SyncLogRow(
            id=None,
            biz_date=biz,
            scope_key=settings.scope_key,
            listing_scope="sale",
            record_count=0,
            page_count=None,
            status="running",
            started_at=stale_started,
            finished_at=None,
            error_msg=None,
        )
    )
    log = repo.get_sync_log(biz, settings.scope_key, "sale")
    recovered = recover_stale_running_log(repo, log, stale_seconds=600)
    assert recovered is not None
    assert recovered.status == "failed"
    assert "timed out" in (recovered.error_msg or "")
