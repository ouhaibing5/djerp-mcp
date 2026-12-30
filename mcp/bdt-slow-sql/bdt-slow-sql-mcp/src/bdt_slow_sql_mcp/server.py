from __future__ import annotations

from typing import Any

from mcp.server.mcpserver import MCPServer

from bdt_slow_sql_mcp.context import (
    build_module_sql_list_body,
    exclusive_end_day,
    extract_page,
    get_context,
    resolve_rds_id,
    summarize_module_sql,
)

mcp = MCPServer("bdt_slow_sql")


def _require_dates(start_day: str, end_day: str) -> tuple[str, str]:
    if not (start_day or "").strip() or not (end_day or "").strip():
        raise ValueError("start_day / end_day 不能为空，格式 YYYY-MM-DD")
    return start_day.strip()[:10], end_day.strip()[:10]


@mcp.tool()
async def list_module_slow_sql(
    start_day: str,
    end_day: str,
    rds_id: str | None = None,
    current_page: int = 1,
    page_size: int = 30,
    ipkey: str = "",
    check_time: str = "flase",
    sort_name: str = "execCount",
    sort_order: str = "desc",
    inclusive_end: bool = True,
    fetch_all_pages: bool = False,
    max_pages: int = 20,
) -> dict:
    """按日期范围查询八达通（鼎尖 RDS 监控）模块慢 SQL 聚合列表。

    对应开放接口 projectm/rdsSlowSql/moduleSqlList（第三方签名，无 Cookie；
    与页面 projectm/monitor/rds/moduleSqlList 同口径）。
    start_day / end_day：YYYY-MM-DD。默认 inclusive_end=true，会把 end_day+1 天传给后端
    （与页面期间选择一致：查 11-03 当天则传 11-03~11-04）。
    rds_id 默认八达通实例 pc-wz9hxihhigk2erpqp（可用环境变量 BDT_RDS_ID 覆盖）。
    sort_name：execCount / maxQueryTimes / maxParseRowCounts。
    check_time：页面历史拼写 flase=全天；ture=仅 08 点后（与前端一致）。
    """
    start, end = _require_dates(start_day, end_day)
    ctx = get_context()
    rid = resolve_rds_id(rds_id, ctx.settings)
    query_end = exclusive_end_day(end) if inclusive_end else end

    all_items: list[dict[str, Any]] = []
    page = max(1, int(current_page))
    pages_fetched = 0
    last_page_meta: dict[str, Any] = {}

    while True:
        body = build_module_sql_list_body(
            query_start_date=start,
            query_end_date=query_end,
            rds_id=rid,
            current_page=page,
            page_size=page_size,
            ipkey=ipkey,
            check_time=check_time,
            sort_name=sort_name,
            sort_order=sort_order,
        )
        result = await ctx.client.module_sql_list(body)
        meta = extract_page(result)
        last_page_meta = meta
        all_items.extend(summarize_module_sql(x) for x in meta["items"])
        pages_fetched += 1
        if not fetch_all_pages:
            break
        page_count = int(meta.get("pageCount") or 1)
        if page >= page_count or pages_fetched >= max(1, int(max_pages)):
            break
        page += 1

    return {
        "ok": True,
        "api": ctx.settings.module_sql_list_api,
        "rdsId": rid,
        "startDay": start,
        "endDay": end,
        "queryStartDate": start,
        "queryEndDate": query_end,
        "inclusiveEnd": inclusive_end,
        "currentPage": last_page_meta.get("currentPage", current_page),
        "pageSize": last_page_meta.get("pageSize", page_size),
        "pageCount": last_page_meta.get("pageCount"),
        "recordCount": last_page_meta.get("recordCount"),
        "pagesFetched": pages_fetched,
        "returnedCount": len(all_items),
        "items": all_items,
    }


def run() -> None:
    mcp.run(transport="stdio")
