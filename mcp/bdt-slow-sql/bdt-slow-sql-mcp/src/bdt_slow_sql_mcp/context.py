from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

from bdt_slow_sql_mcp.config import (
    DEFAULT_PAGE_SIZE,
    MAX_PAGE_SIZE,
    Settings,
    get_settings,
)
from bdt_slow_sql_mcp.erp.client import ErpClient


@dataclass
class AppContext:
    settings: Settings
    client: ErpClient


_context: AppContext | None = None


def get_context() -> AppContext:
    global _context
    if _context is None:
        settings = get_settings()
        client = ErpClient(settings)
        _context = AppContext(settings=settings, client=client)
    return _context


def reset_context() -> None:
    global _context
    _context = None


def clamp_page_size(page_size: int, *, default: int = DEFAULT_PAGE_SIZE) -> int:
    try:
        n = int(page_size)
    except (TypeError, ValueError):
        n = default
    return max(1, min(n, MAX_PAGE_SIZE))


def exclusive_end_day(end_day: str) -> str:
    """UI 期间：queryEndDate 传「含当日的次日」，控制器拼 00:00:00 后按 <= 过滤。"""
    d = datetime.strptime(end_day[:10], "%Y-%m-%d").date()
    return (d + timedelta(days=1)).isoformat()


def resolve_rds_id(rds_id: str | None, settings: Settings) -> str:
    value = (rds_id or "").strip() or (settings.default_rds_id or "").strip()
    if not value:
        raise ValueError("rds_id 为空，请传参或配置 BDT_RDS_ID")
    return value


def build_module_sql_list_body(
    *,
    query_start_date: str,
    query_end_date: str,
    rds_id: str,
    current_page: int = 1,
    page_size: int = DEFAULT_PAGE_SIZE,
    ipkey: str = "",
    check_time: str = "flase",
    sort_name: str = "execCount",
    sort_order: str = "desc",
) -> dict[str, Any]:
    """对齐浏览器 moduleSqlList 表单字段（含历史拼写 flase/ture）。"""
    return {
        "checkTime": (check_time or "flase").strip() or "flase",
        "rdsid": rds_id,
        "queryStartDate": query_start_date[:10],
        "queryEndDate": query_end_date[:10],
        "ipkey": ipkey or "",
        "currentPage": max(1, int(current_page)),
        "pageSize": clamp_page_size(page_size),
        "sortname": sort_name or "execCount",
        "sortorder": sort_order or "desc",
    }


def summarize_module_sql(item: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": item.get("id"),
        "moduleSqlText": item.get("moduleSqlText"),
        "maxQueryTimes": item.get("maxQueryTimes"),
        "maxParseRowCounts": item.get("maxParseRowCounts"),
        "execCount": item.get("execCount"),
    }


def extract_page(result: dict[str, Any]) -> dict[str, Any]:
    """兼容 data 包装与顶层分页两种返回。"""
    data = result.get("data")
    if isinstance(data, dict) and (
        "items" in data or "recordCount" in data or "currentPage" in data
    ):
        page = data
    else:
        page = result
    items = page.get("items") if isinstance(page, dict) else None
    if not isinstance(items, list):
        items = []
    return {
        "currentPage": page.get("currentPage") if isinstance(page, dict) else None,
        "pageSize": page.get("pageSize") if isinstance(page, dict) else None,
        "pageCount": page.get("pageCount") if isinstance(page, dict) else None,
        "recordCount": page.get("recordCount") if isinstance(page, dict) else len(items),
        "items": items,
    }
