from __future__ import annotations

import json

import pytest

from erp_property_mcp.config import Settings
from erp_property_mcp.db.repository import Repository
from erp_property_mcp.db.schema import open_database
from erp_property_mcp.desensitize import (
    apply_building_room_policy,
    mask_building_room_fields,
    normalize_building_room_display,
    resolve_building_room_display,
)
from erp_property_mcp.mappers import map_listing_item
from erp_property_mcp.services.sync import sync_listings

from conftest import EXAMPLE_ERP_ENV


SAMPLE_ITEM = {
    "id": "1",
    "number": "P001",
    "listingTypeEng": "SALE",
    "buildName": "2栋2单元",
    "returnRoomNumber": "501 ",
    "roomNumber": "501",
    "roomNumberStr": "5层 501",
}


def test_normalize_building_room_display_defaults_to_mask() -> None:
    assert normalize_building_room_display(None) == "mask"
    assert normalize_building_room_display("") == "mask"
    assert normalize_building_room_display("mask") == "mask"
    assert normalize_building_room_display("show") == "show"
    assert normalize_building_room_display("显示") == "show"


def test_resolve_building_room_display_override_wins() -> None:
    assert (
        resolve_building_room_display(settings_value="mask", override="show") == "show"
    )
    assert (
        resolve_building_room_display(settings_value="show", override="mask") == "mask"
    )


def test_mask_building_room_fields() -> None:
    masked = mask_building_room_fields(SAMPLE_ITEM)
    assert masked["buildName"] == "***"
    assert masked["returnRoomNumber"] == "***"
    assert masked["roomNumber"] == "***"
    assert masked["roomNumberStr"] == "**层 ***"
    assert masked["number"] == "P001"


def test_map_listing_item_show_includes_building_fields() -> None:
    masked_item = mask_building_room_fields(SAMPLE_ITEM)
    masked_mapped = map_listing_item(masked_item, show_building_room=False)
    assert "buildName" not in masked_mapped
    assert masked_mapped["roomNumberStr"] == "**层 ***"

    show_mapped = map_listing_item(SAMPLE_ITEM, show_building_room=True)
    assert show_mapped["buildName"] == "2栋2单元"
    assert show_mapped["returnRoomNumber"] == "501 "
    assert show_mapped["roomNumber"] == "501"
    assert show_mapped["roomNumberStr"] == "5层 501"


class FakeErpClient:
    def __init__(self, items: list[dict]) -> None:
        self.items = items

    async def list_status(self, body):  # noqa: ANN001
        return {
            "resultType": 1,
            "data": {"statusCount": {"SALECOUNT": len(self.items)}},
        }

    async def list_index_data(self, body):  # noqa: ANN001
        return {
            "resultType": 1,
            "data": {
                "items": self.items,
                "pageCount": 1,
                "recordCount": len(self.items),
                "currentPage": 1,
            },
        }

    async def get_deal_list(self, body):  # noqa: ANN001
        return {
            "resultType": 1,
            "data": {"items": [], "pageCount": 1, "recordCount": 0, "currentPage": 1},
        }


@pytest.fixture
def settings() -> Settings:
    return Settings(**EXAMPLE_ERP_ENV)


@pytest.fixture
def repo(tmp_path) -> Repository:
    conn = open_database(tmp_path / "mask.db")
    return Repository(conn)


@pytest.mark.asyncio
async def test_sync_stores_masked_payload_by_default(
    settings: Settings, repo: Repository
) -> None:
    client = FakeErpClient([SAMPLE_ITEM.copy()])
    result = await sync_listings(
        settings=settings,
        repo=repo,
        client=client,
        force=True,
    )
    assert result["buildingRoomDisplay"] == "mask"
    rows, _ = repo.search_listings(
        scope_key=settings.scope_key,
        synced_date=result["bizDate"],
        current_page=1,
        page_size=1,
    )
    stored = json.loads(rows[0].payload_json)
    assert stored["buildName"] == "***"
    assert stored["roomNumberStr"] == "**层 ***"


@pytest.mark.asyncio
async def test_sync_stores_raw_payload_when_show(
    settings: Settings, repo: Repository
) -> None:
    client = FakeErpClient([SAMPLE_ITEM.copy()])
    result = await sync_listings(
        settings=settings,
        repo=repo,
        client=client,
        force=True,
        building_room_display="show",
    )
    assert result["buildingRoomDisplay"] == "show"
    rows, _ = repo.search_listings(
        scope_key=settings.scope_key,
        synced_date=result["bizDate"],
        current_page=1,
        page_size=1,
    )
    stored = json.loads(rows[0].payload_json)
    assert stored["buildName"] == "2栋2单元"
    assert stored["roomNumberStr"] == "5层 501"


def test_apply_building_room_policy_show_keeps_original() -> None:
    shown = apply_building_room_policy(SAMPLE_ITEM, show_building_room=True)
    assert shown["buildName"] == "2栋2单元"
