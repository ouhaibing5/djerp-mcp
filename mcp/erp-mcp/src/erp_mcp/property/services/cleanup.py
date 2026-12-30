"""清理过期房源/成交缓存，避免多租户快照无限堆积。"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from erp_mcp.config import cache_keep_days
from erp_mcp.context import get_repo
from erp_mcp.property.db.repository import Repository
from erp_mcp.property.mappers import today_shanghai


def cache_cutoff_date(*, keep_days: int | None = None, biz_date: str | None = None) -> str:
    days = keep_days if keep_days is not None else cache_keep_days()
    current = datetime.strptime((biz_date or today_shanghai())[:10], "%Y-%m-%d").date()
    return (current - timedelta(days=max(days, 1) - 1)).isoformat()


def purge_stale_cache(
    repo: Repository | None = None,
    *,
    keep_days: int | None = None,
    biz_date: str | None = None,
) -> dict[str, Any]:
    cutoff = cache_cutoff_date(keep_days=keep_days, biz_date=biz_date)
    target = repo or get_repo()
    deleted = target.purge_before(cutoff)
    return {
        "ok": True,
        "cutoffDate": cutoff,
        "keepDays": keep_days if keep_days is not None else cache_keep_days(),
        **deleted,
    }
