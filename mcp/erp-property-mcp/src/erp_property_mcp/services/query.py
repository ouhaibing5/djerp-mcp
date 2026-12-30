from __future__ import annotations

import json
from typing import Any

from erp_property_mcp.config import Settings
from erp_property_mcp.db.repository import Repository
from erp_property_mcp.desensitize import DEAL_ROOM_FIELDS, MASK_PLACEHOLDER, resolve_building_room_display
from erp_property_mcp.erp.client import ErpClient
from erp_property_mcp.mappers import map_deal_item, map_listing_item, today_shanghai
from erp_property_mcp.services.sync import ensure_deals_synced, ensure_listings_synced


async def search_listings(
    *,
    settings: Settings,
    repo: Repository,
    client: ErpClient,
    number: str | None = None,
    key_word: str | None = None,
    current_page: int = 1,
    page_size: int = 50,
    auto_sync: bool = True,
    building_room_display: str | None = None,
) -> dict[str, Any]:
    display_mode = resolve_building_room_display(
        settings_value=settings.erp_building_room_display,
        override=building_room_display,
    )
    show_building_room = display_mode == "show"

    if auto_sync:
        # 仅补在售，不连带全量成交，避免查询超时
        await ensure_listings_synced(
            settings=settings,
            repo=repo,
            client=client,
            building_room_display=building_room_display,
        )

    biz_date = today_shanghai()
    rows, total = repo.search_listings(
        scope_key=settings.scope_key,
        synced_date=biz_date,
        number=number,
        key_word=key_word,
        current_page=current_page,
        page_size=page_size,
    )
    items: list[dict[str, Any]] = []
    for row in rows:
        raw = json.loads(row.payload_json)
        items.append(map_listing_item(raw, show_building_room=show_building_room))

    page_count = (total + page_size - 1) // page_size if page_size > 0 else 0
    return {
        "ok": True,
        "bizDate": biz_date,
        "buildingRoomDisplay": display_mode,
        "recordCount": total,
        "currentPage": current_page,
        "pageSize": page_size,
        "pageCount": page_count,
        "items": items,
    }


def _ensure_deal_room_masked(item: dict[str, Any]) -> dict[str, Any]:
    """查询出口再次兜底：房号类字段不得明文返回。"""
    for field in DEAL_ROOM_FIELDS:
        value = item.get(field)
        if value not in (None, "", MASK_PLACEHOLDER) and field != "roomNumberStr":
            item[field] = MASK_PLACEHOLDER
        elif field == "roomNumberStr" and value not in (None, ""):
            text = str(value)
            if "***" not in text and text != MASK_PLACEHOLDER:
                item[field] = MASK_PLACEHOLDER
    return item


async def search_deals(
    *,
    settings: Settings,
    repo: Repository,
    client: ErpClient,
    garden_id: str | None = None,
    garden_name: str | None = None,
    key_word: str | None = None,
    deal_start_date: str | None = None,
    deal_end_date: str | None = None,
    current_page: int = 1,
    page_size: int = 50,
    auto_sync: bool = True,
) -> dict[str, Any]:
    """查询本地历史成交（独立表）；默认按小区，用于报告比价。"""
    sync_meta: dict[str, Any] | None = None
    if auto_sync:
        # 仅补成交，绝不触发在售全量同步（避免 MCP -32001 超时）
        sync_meta = await ensure_deals_synced(
            settings=settings,
            repo=repo,
            client=client,
        )

    if not any(
        [
            (garden_id or "").strip(),
            (garden_name or "").strip(),
            (key_word or "").strip(),
        ]
    ):
        return {
            "ok": False,
            "error": "请至少提供 gardenId、gardenName 或 keyWord（建议小区名）",
            "sync": sync_meta,
        }

    biz_date = today_shanghai()
    # 优先查当日；若当日无数据则回退到该租户全部已缓存成交（仍脱敏）
    rows, total = repo.search_deals(
        scope_key=settings.scope_key,
        synced_date=biz_date,
        garden_id=garden_id,
        garden_name=garden_name,
        key_word=key_word,
        deal_start_date=deal_start_date,
        deal_end_date=deal_end_date,
        current_page=current_page,
        page_size=page_size,
    )
    data_biz_date: str | None = biz_date
    if total == 0:
        rows, total = repo.search_deals(
            scope_key=settings.scope_key,
            synced_date=None,
            garden_id=garden_id,
            garden_name=garden_name,
            key_word=key_word,
            deal_start_date=deal_start_date,
            deal_end_date=deal_end_date,
            current_page=current_page,
            page_size=page_size,
        )
        data_biz_date = None

    items: list[dict[str, Any]] = []
    for row in rows:
        raw = json.loads(row.payload_json)
        mapped = map_deal_item(raw)
        items.append(_ensure_deal_room_masked(mapped))

    page_count = (total + page_size - 1) // page_size if page_size > 0 else 0
    return {
        "ok": True,
        "bizDate": biz_date,
        "dataSyncedDate": data_biz_date or (rows[0].synced_date if rows else None),
        "recordCount": total,
        "currentPage": current_page,
        "pageSize": page_size,
        "pageCount": page_count,
        "gardenId": garden_id,
        "gardenName": garden_name,
        "keyWord": key_word,
        "dealStartDate": deal_start_date,
        "dealEndDate": deal_end_date,
        "roomFieldsMasked": True,
        "sync": sync_meta,
        "items": items,
    }
