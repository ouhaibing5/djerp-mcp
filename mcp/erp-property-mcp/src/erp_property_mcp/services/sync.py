from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone
from typing import Any

from erp_property_mcp.config import (
    DEAL_HISTORY_YEARS,
    DEAL_LISTING_TYPES,
    DEAL_PAGE_SIZE,
    DEFAULT_PAGE_SIZE,
    LISTING_SCOPE_DEAL,
    LISTING_SCOPE_SALE,
    LISTING_TYPE_FILTER,
    SYNC_RUNNING_STALE_SECONDS,
    Settings,
)
from erp_property_mcp.db.repository import Repository, SyncLogRow
from erp_property_mcp.desensitize import (
    apply_building_room_policy,
    mask_deal_room_fields,
    resolve_building_room_display,
)
from erp_property_mcp.erp.client import ErpClient
from erp_property_mcp.mappers import (
    today_shanghai,
    tomorrow_shanghai,
    utc_now_iso,
    years_ago_shanghai,
)

logger = logging.getLogger(__name__)


def _parse_iso_timestamp(value: str | None) -> datetime | None:
    if not value:
        return None
    text = value.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        return datetime.fromisoformat(text)
    except ValueError:
        return None


def recover_stale_running_log(
    repo: Repository,
    log: SyncLogRow | None,
    *,
    stale_seconds: int = SYNC_RUNNING_STALE_SECONDS,
) -> SyncLogRow | None:
    """将超时未结束的 running 日志标记为 failed，避免查询反复卡死。"""
    if log is None or log.status != "running":
        return log
    started = _parse_iso_timestamp(log.started_at)
    if started is None:
        return log
    if started.tzinfo is None:
        started = started.replace(tzinfo=timezone.utc)
    age = (datetime.now(timezone.utc) - started.astimezone(timezone.utc)).total_seconds()
    if age < stale_seconds:
        return log
    finished_at = utc_now_iso()
    recovered = SyncLogRow(
        id=log.id,
        biz_date=log.biz_date,
        scope_key=log.scope_key,
        listing_scope=log.listing_scope,
        record_count=log.record_count,
        page_count=log.page_count,
        status="failed",
        started_at=log.started_at,
        finished_at=finished_at,
        error_msg=(
            f"sync timed out: stuck in running for {int(age)}s "
            f"(>{stale_seconds}s), marked failed for retry"
        ),
    )
    repo.upsert_sync_log(recovered)
    logger.warning(
        "recovered stale running sync log scope=%s biz_date=%s age=%ss",
        log.listing_scope,
        log.biz_date,
        int(age),
    )
    return recovered


def _should_skip_sync(log: SyncLogRow | None, *, force: bool) -> dict[str, Any] | None:
    """返回 skip 结果 dict；None 表示应继续同步。"""
    if force or log is None:
        return None
    if log.status == "success":
        return {
            "skipped": True,
            "inProgress": False,
            "recordCount": log.record_count,
            "pageCount": log.page_count,
        }
    if log.status == "running":
        return {
            "skipped": True,
            "inProgress": True,
            "recordCount": log.record_count,
            "pageCount": log.page_count,
            "message": "同步进行中，跳过重复拉取",
        }
    return None


def is_scope_synced(
    repo: Repository,
    *,
    biz_date: str,
    scope_key: str,
    listing_scope: str,
) -> bool:
    log = repo.get_sync_log(biz_date, scope_key, listing_scope)
    log = recover_stale_running_log(repo, log)
    return log is not None and log.status == "success"


def build_list_request_body(*, current_page: int, page_size: int) -> dict[str, Any]:
    return {
        "isRecommendSort": "isRecommendSort,isPowerSort",
        "sortname": "maxReceiveDate",
        "sortorder": "desc",
        "listingTypeKey": "sale",
        "stopFlag": "0",
        "QYQX": "no",
        "currentPage": current_page,
        "pageSize": page_size,
        "eliminatePhoto": False,
        "listingType": LISTING_TYPE_FILTER,
    }


def build_deal_list_request_body(
    *,
    current_page: int,
    page_size: int,
    deal_start_date: str,
    deal_end_date: str,
) -> dict[str, Any]:
    return {
        "currentPage": current_page,
        "pageSize": page_size,
        "dealStartDate": deal_start_date,
        "dealEndDate": deal_end_date,
        "listingTypes": DEAL_LISTING_TYPES,
        "sortname": "dealTime",
        "sortorder": "desc",
        "hasPhotoNum": "",
        "eliminatePhoto": False,
        "keyType": "",
        "keyWord": "",
    }


async def fetch_status_counts(client: ErpClient) -> dict[str, Any]:
    body = build_list_request_body(current_page=1, page_size=1)
    payload = await client.list_status(body)
    data = payload.get("data") or {}
    status_count = data.get("statusCount") or {}
    return {
        "ok": True,
        "statusCount": status_count,
        "saleCount": status_count.get("SALECOUNT"),
        "validCount": status_count.get("VALIDCOUNT"),
        "rentCount": status_count.get("RENTCOUNT"),
    }


async def _sync_sale_listings(
    *,
    settings: Settings,
    repo: Repository,
    client: ErpClient,
    force: bool,
    biz_date: str,
    building_room_display: str | None,
) -> dict[str, Any]:
    scope_key = settings.scope_key
    started_at = utc_now_iso()
    display_mode = resolve_building_room_display(
        settings_value=settings.erp_building_room_display,
        override=building_room_display,
    )
    show_building_room = display_mode == "show"

    existing = recover_stale_running_log(
        repo, repo.get_sync_log(biz_date, scope_key, LISTING_SCOPE_SALE)
    )
    skip = _should_skip_sync(existing, force=force)
    if skip is not None:
        return {
            "ok": True,
            "bizDate": biz_date,
            "buildingRoomDisplay": display_mode,
            "message": skip.get("message") or "当日房源已成功同步，跳过远程拉取",
            **skip,
        }

    repo.upsert_sync_log(
        SyncLogRow(
            id=None,
            biz_date=biz_date,
            scope_key=scope_key,
            listing_scope=LISTING_SCOPE_SALE,
            record_count=0,
            page_count=None,
            status="running",
            started_at=started_at,
            finished_at=None,
            error_msg=None,
        )
    )

    try:
        status_payload = await fetch_status_counts(client)
        sale_count = int(status_payload.get("saleCount") or 0)
        page_size = DEFAULT_PAGE_SIZE
        estimated_pages = max((sale_count + page_size - 1) // page_size, 1)

        repo.delete_listings_for_scope(scope_key, biz_date)
        total_upserted = 0
        page_count = 0
        last_page = estimated_pages
        current_page = 1

        while current_page <= last_page:
            body = build_list_request_body(current_page=current_page, page_size=page_size)
            payload = await client.list_index_data(body)
            data = payload.get("data") or {}
            items = data.get("items") or []
            if not isinstance(items, list):
                items = []
            upserted = repo.upsert_listings_batch(
                [
                    apply_building_room_policy(item, show_building_room=show_building_room)
                    for item in items
                ],
                scope_key=scope_key,
                synced_date=biz_date,
            )
            total_upserted += upserted
            page_count = current_page
            api_page_count = data.get("pageCount")
            if isinstance(api_page_count, int) and api_page_count > 0:
                last_page = api_page_count
            if current_page >= last_page:
                break
            current_page += 1
            if settings.erp_page_delay_seconds > 0:
                await asyncio.sleep(settings.erp_page_delay_seconds)

        finished_at = utc_now_iso()
        repo.upsert_sync_log(
            SyncLogRow(
                id=None,
                biz_date=biz_date,
                scope_key=scope_key,
                listing_scope=LISTING_SCOPE_SALE,
                record_count=total_upserted,
                page_count=page_count,
                status="success",
                started_at=started_at,
                finished_at=finished_at,
                error_msg=None,
            )
        )
        return {
            "ok": True,
            "skipped": False,
            "bizDate": biz_date,
            "recordCount": total_upserted,
            "pageCount": page_count,
            "estimatedSaleCount": sale_count,
            "buildingRoomDisplay": display_mode,
            "startedAt": started_at,
            "finishedAt": finished_at,
        }
    except Exception as exc:  # noqa: BLE001
        logger.exception("listing sync failed")
        repo.upsert_sync_log(
            SyncLogRow(
                id=None,
                biz_date=biz_date,
                scope_key=scope_key,
                listing_scope=LISTING_SCOPE_SALE,
                record_count=repo.count_listings(scope_key, biz_date),
                page_count=None,
                status="failed",
                started_at=started_at,
                finished_at=utc_now_iso(),
                error_msg=str(exc),
            )
        )
        return {"ok": False, "skipped": False, "bizDate": biz_date, "error": str(exc)}


async def _sync_deals(
    *,
    settings: Settings,
    repo: Repository,
    client: ErpClient,
    force: bool,
    biz_date: str,
) -> dict[str, Any]:
    """同步近 DEAL_HISTORY_YEARS 年售成交；入库前强制脱敏房号类字段。"""
    scope_key = settings.scope_key
    started_at = utc_now_iso()
    deal_start = years_ago_shanghai(DEAL_HISTORY_YEARS)
    deal_end = tomorrow_shanghai()

    existing = recover_stale_running_log(
        repo, repo.get_sync_log(biz_date, scope_key, LISTING_SCOPE_DEAL)
    )
    skip = _should_skip_sync(existing, force=force)
    if skip is not None:
        return {
            "ok": True,
            "bizDate": biz_date,
            "dealStartDate": deal_start,
            "dealEndDate": deal_end,
            "historyYears": DEAL_HISTORY_YEARS,
            "roomFieldsMasked": True,
            "message": skip.get("message") or "当日成交已成功同步，跳过远程拉取",
            **skip,
        }

    repo.upsert_sync_log(
        SyncLogRow(
            id=None,
            biz_date=biz_date,
            scope_key=scope_key,
            listing_scope=LISTING_SCOPE_DEAL,
            record_count=0,
            page_count=None,
            status="running",
            started_at=started_at,
            finished_at=None,
            error_msg=None,
        )
    )

    try:
        page_size = DEAL_PAGE_SIZE
        # 先拉第 1 页拿 pageCount
        first_body = build_deal_list_request_body(
            current_page=1,
            page_size=page_size,
            deal_start_date=deal_start,
            deal_end_date=deal_end,
        )
        first_payload = await client.get_deal_list(first_body)
        first_data = first_payload.get("data") or {}
        api_page_count = first_data.get("pageCount")
        last_page = int(api_page_count) if isinstance(api_page_count, int) and api_page_count > 0 else 1
        record_hint = first_data.get("recordCount")

        repo.delete_deals_for_scope(scope_key, biz_date)
        total_upserted = 0
        page_count = 0
        current_page = 1

        while current_page <= last_page:
            if current_page == 1:
                data = first_data
            else:
                body = build_deal_list_request_body(
                    current_page=current_page,
                    page_size=page_size,
                    deal_start_date=deal_start,
                    deal_end_date=deal_end,
                )
                payload = await client.get_deal_list(body)
                data = payload.get("data") or {}
                api_page_count = data.get("pageCount")
                if isinstance(api_page_count, int) and api_page_count > 0:
                    last_page = api_page_count

            items = data.get("items") or []
            if not isinstance(items, list):
                items = []
            # 成交一律强制脱敏，不允许保留明文房号
            upserted = repo.upsert_deals_batch(
                [mask_deal_room_fields(item) for item in items if isinstance(item, dict)],
                scope_key=scope_key,
                synced_date=biz_date,
            )
            total_upserted += upserted
            page_count = current_page
            if current_page >= last_page:
                break
            current_page += 1
            if settings.erp_page_delay_seconds > 0:
                await asyncio.sleep(settings.erp_page_delay_seconds)

        finished_at = utc_now_iso()
        repo.upsert_sync_log(
            SyncLogRow(
                id=None,
                biz_date=biz_date,
                scope_key=scope_key,
                listing_scope=LISTING_SCOPE_DEAL,
                record_count=total_upserted,
                page_count=page_count,
                status="success",
                started_at=started_at,
                finished_at=finished_at,
                error_msg=None,
            )
        )
        return {
            "ok": True,
            "skipped": False,
            "bizDate": biz_date,
            "recordCount": total_upserted,
            "pageCount": page_count,
            "estimatedDealCount": record_hint,
            "dealStartDate": deal_start,
            "dealEndDate": deal_end,
            "historyYears": DEAL_HISTORY_YEARS,
            "roomFieldsMasked": True,
            "startedAt": started_at,
            "finishedAt": finished_at,
        }
    except Exception as exc:  # noqa: BLE001
        logger.exception("deal sync failed")
        repo.upsert_sync_log(
            SyncLogRow(
                id=None,
                biz_date=biz_date,
                scope_key=scope_key,
                listing_scope=LISTING_SCOPE_DEAL,
                record_count=repo.count_deals(scope_key, biz_date),
                page_count=None,
                status="failed",
                started_at=started_at,
                finished_at=utc_now_iso(),
                error_msg=str(exc),
            )
        )
        return {
            "ok": False,
            "skipped": False,
            "bizDate": biz_date,
            "dealStartDate": deal_start,
            "dealEndDate": deal_end,
            "historyYears": DEAL_HISTORY_YEARS,
            "error": str(exc),
        }


async def sync_listings(
    *,
    settings: Settings,
    repo: Repository,
    client: ErpClient,
    force: bool = False,
    biz_date: str | None = None,
    building_room_display: str | None = None,
) -> dict[str, Any]:
    """同步有效房源 + 近 3 年历史成交到本地（同一入口）。"""
    biz_date = biz_date or today_shanghai()
    listings = await _sync_sale_listings(
        settings=settings,
        repo=repo,
        client=client,
        force=force,
        biz_date=biz_date,
        building_room_display=building_room_display,
    )
    deals = await _sync_deals(
        settings=settings,
        repo=repo,
        client=client,
        force=force,
        biz_date=biz_date,
    )
    ok = bool(listings.get("ok")) and bool(deals.get("ok"))
    return {
        "ok": ok,
        "skipped": bool(listings.get("skipped")) and bool(deals.get("skipped")),
        "bizDate": biz_date,
        # 兼容旧字段：仍以在售房源为主
        "recordCount": listings.get("recordCount"),
        "pageCount": listings.get("pageCount"),
        "estimatedSaleCount": listings.get("estimatedSaleCount"),
        "buildingRoomDisplay": listings.get("buildingRoomDisplay"),
        "startedAt": listings.get("startedAt"),
        "finishedAt": listings.get("finishedAt") or deals.get("finishedAt"),
        "message": listings.get("message"),
        "error": listings.get("error") or deals.get("error"),
        "listings": listings,
        "deals": deals,
        "dealRecordCount": deals.get("recordCount"),
        "dealPageCount": deals.get("pageCount"),
    }


async def ensure_listings_synced(
    *,
    settings: Settings,
    repo: Repository,
    client: ErpClient,
    building_room_display: str | None = None,
) -> dict[str, Any]:
    """仅确保当日在售房源已同步（不拉成交）。"""
    biz_date = today_shanghai()
    if is_scope_synced(
        repo,
        biz_date=biz_date,
        scope_key=settings.scope_key,
        listing_scope=LISTING_SCOPE_SALE,
    ):
        return {"ok": True, "skipped": True, "bizDate": biz_date}
    return await _sync_sale_listings(
        settings=settings,
        repo=repo,
        client=client,
        force=False,
        biz_date=biz_date,
        building_room_display=building_room_display,
    )


async def ensure_deals_synced(
    *,
    settings: Settings,
    repo: Repository,
    client: ErpClient,
) -> dict[str, Any]:
    """仅确保当日成交已同步（不拉在售全量，避免查询超时）。"""
    biz_date = today_shanghai()
    if is_scope_synced(
        repo,
        biz_date=biz_date,
        scope_key=settings.scope_key,
        listing_scope=LISTING_SCOPE_DEAL,
    ):
        return {"ok": True, "skipped": True, "bizDate": biz_date}
    return await _sync_deals(
        settings=settings,
        repo=repo,
        client=client,
        force=False,
        biz_date=biz_date,
    )


def get_sync_status(
    repo: Repository,
    settings: Settings,
    *,
    biz_date: str | None = None,
) -> dict[str, Any]:
    biz_date = biz_date or today_shanghai()
    scope_key = settings.scope_key
    listing_log = recover_stale_running_log(
        repo, repo.get_sync_log(biz_date, scope_key, LISTING_SCOPE_SALE)
    )
    deal_log = recover_stale_running_log(
        repo, repo.get_sync_log(biz_date, scope_key, LISTING_SCOPE_DEAL)
    )
    latest_listing = repo.get_latest_sync_log(scope_key, LISTING_SCOPE_SALE)
    latest_deal = repo.get_latest_sync_log(scope_key, LISTING_SCOPE_DEAL)
    return {
        "ok": True,
        "bizDate": biz_date,
        "todaySynced": listing_log is not None and listing_log.status == "success",
        "todayDealSynced": deal_log is not None and deal_log.status == "success",
        "todayLog": _sync_log_to_dict(listing_log) if listing_log else None,
        "todayDealLog": _sync_log_to_dict(deal_log) if deal_log else None,
        "latestLog": _sync_log_to_dict(latest_listing) if latest_listing else None,
        "latestDealLog": _sync_log_to_dict(latest_deal) if latest_deal else None,
        "localCount": repo.count_listings(scope_key, biz_date),
        "localDealCount": repo.count_deals(scope_key, biz_date),
    }


def _sync_log_to_dict(log: SyncLogRow) -> dict[str, Any]:
    return {
        "bizDate": log.biz_date,
        "recordCount": log.record_count,
        "pageCount": log.page_count,
        "status": log.status,
        "startedAt": log.started_at,
        "finishedAt": log.finished_at,
        "errorMsg": log.error_msg,
    }
