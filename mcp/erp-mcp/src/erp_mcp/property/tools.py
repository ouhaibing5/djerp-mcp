from __future__ import annotations

from mcp.server.mcpserver import MCPServer

from erp_mcp.context import get_context
from erp_mcp.property.mappers import today_shanghai
from erp_mcp.property.services.cleanup import purge_stale_cache
from erp_mcp.property.services.images import fetch_listing_images
from erp_mcp.property.services.query import search_deals, search_listings
from erp_mcp.property.services.sync import fetch_status_counts, get_sync_status, sync_listings


def register_tools(mcp: MCPServer) -> None:
    @mcp.tool()
    async def sync_erp_listings(
        force: bool = False,
        building_room_display: str | None = None,
    ) -> dict:
        """全量同步：在售/租售有效房源 + 近3年历史成交到服务端缓存。

        当日房源与成交均已成功且 force=false 时各自跳过。
        成交入库强制脱敏房号（roomNumber/roomNumberStr/buildRoomNumber/buildName 等）。
        building_room_display: 仅影响在售房源楼栋房号；mask=脱敏（默认），show=显示。
        """
        ctx = get_context()
        result = await sync_listings(
            settings=ctx.settings,
            repo=ctx.repo,
            client=ctx.client,
            force=force,
            building_room_display=building_room_display,
        )
        result["cleanup"] = purge_stale_cache(ctx.repo)
        return result

    @mcp.tool()
    async def get_erp_listing_sync_status(biz_date: str | None = None) -> dict:
        """查询指定业务日（默认今日）的同步日志与本地条数。"""
        ctx = get_context()
        return get_sync_status(ctx.repo, ctx.settings, biz_date=biz_date)

    @mcp.tool()
    async def search_erp_listings(
        number: str | None = None,
        key_word: str | None = None,
        current_page: int = 1,
        page_size: int = 50,
        auto_sync: bool = True,
        building_room_display: str | None = None,
    ) -> dict:
        """查询本地缓存房源；默认先确保当日已同步。编号优先用 number。

        building_room_display: 楼栋房号展示，mask=脱敏（默认），show=显示明文 buildName/房号字段。
        """
        ctx = get_context()
        return await search_listings(
            settings=ctx.settings,
            repo=ctx.repo,
            client=ctx.client,
            number=number,
            key_word=key_word,
            current_page=current_page,
            page_size=page_size,
            auto_sync=auto_sync,
            building_room_display=building_room_display,
        )

    @mcp.tool()
    async def get_erp_listing_status_counts() -> dict:
        """调用鼎尖 listStatus 返回各类型房源计数（不写本地库）。"""
        ctx = get_context()
        body_date = today_shanghai()
        result = await fetch_status_counts(ctx.client)
        result["bizDate"] = body_date
        return result

    @mcp.tool()
    async def get_erp_listing_images(
        room_listing_id: str | None = None,
        number: str | None = None,
        current_page: int = 1,
        include_video: bool = True,
        max_items: int | None = 12,
    ) -> dict:
        """按房源 ID（或编号）查询实勘/户型图片，返回可直接用于报告的 fullUrl。

        room_listing_id 与 number 至少传一个；仅有编号时从本地缓存解析 ID。
        max_items 默认 12（报告画廊）；传 null/0 表示本页全部返回。
        """
        ctx = get_context()
        limit = None if max_items is None or max_items <= 0 else max_items
        return await fetch_listing_images(
            settings=ctx.settings,
            repo=ctx.repo,
            client=ctx.client,
            room_listing_id=room_listing_id,
            number=number,
            current_page=current_page,
            include_video=include_video,
            max_items=limit,
        )

    @mcp.tool()
    async def search_erp_deals(
        garden_id: str | None = None,
        garden_name: str | None = None,
        key_word: str | None = None,
        deal_start_date: str | None = None,
        deal_end_date: str | None = None,
        current_page: int = 1,
        page_size: int = 50,
        auto_sync: bool = True,
    ) -> dict:
        """查询本地历史成交（独立 deal_cache 表），按小区做比价/报告。

        至少传 garden_id / garden_name / key_word 之一；房号类字段已脱敏。
        auto_sync 仅补成交缓存，不会触发在售房源全量同步（避免请求超时）。
        """
        ctx = get_context()
        return await search_deals(
            settings=ctx.settings,
            repo=ctx.repo,
            client=ctx.client,
            garden_id=garden_id,
            garden_name=garden_name,
            key_word=key_word,
            deal_start_date=deal_start_date,
            deal_end_date=deal_end_date,
            current_page=current_page,
            page_size=page_size,
            auto_sync=auto_sync,
        )
