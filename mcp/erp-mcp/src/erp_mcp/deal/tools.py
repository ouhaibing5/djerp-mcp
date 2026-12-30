from __future__ import annotations

from typing import Any

from mcp.server.mcpserver import MCPServer

from erp_mcp.context import get_context
from erp_mcp.deal.normalize import (
    exclusive_end_date,
    map_deal_bill_item,
    month_start_shanghai,
    resolve_date_type,
    resolve_sale_type,
    summarize_stat_map,
)
from erp_mcp.property.mappers import today_shanghai

_MAX_PAGE_SIZE = 100
_MAX_FETCH_PAGES = 10


def _page_payload(payload: dict[str, Any]) -> dict[str, Any]:
    data = payload.get("data") or {}
    return data if isinstance(data, dict) else {}


async def search_deal_reports(
    *,
    start_date: str | None = None,
    end_date: str | None = None,
    date_type: str | None = None,
    sale_type: str | None = None,
    key_word: str | None = None,
    current_page: int = 1,
    page_size: int = 50,
    fetch_all: bool = False,
) -> dict[str, Any]:
    resolved_date_type = resolve_date_type(date_type)
    resolved_sale_type = resolve_sale_type(sale_type)
    start = (start_date or month_start_shanghai())[:10]
    end_inclusive = (end_date or today_shanghai())[:10]
    size = min(max(int(page_size or 50), 1), _MAX_PAGE_SIZE)
    page = max(int(current_page or 1), 1)

    body: dict[str, Any] = {
        "startDate": start,
        "endDate": exclusive_end_date(end_inclusive),
        "dateType": resolved_date_type,
        "sortname": "dealDate" if resolved_date_type == "dealDate" else "createDate",
        "sortorder": "desc",
        "currentPage": str(page),
        "pageSize": str(size),
    }
    if resolved_sale_type:
        body["saleType"] = resolved_sale_type
    if key_word and str(key_word).strip():
        body["keyWord"] = str(key_word).strip()

    client = get_context().client
    first = _page_payload(await client.get_deal_bill_data(body))
    raw_items = list(first.get("items") or [])
    page_count = int(first.get("pageCount") or 1)
    record_count = int(first.get("recordCount") or len(raw_items))
    fetched_pages = 1

    if fetch_all:
        next_page = page + 1
        while next_page <= page_count and fetched_pages < _MAX_FETCH_PAGES:
            body["currentPage"] = str(next_page)
            more = _page_payload(await client.get_deal_bill_data(body))
            raw_items.extend(more.get("items") or [])
            fetched_pages += 1
            next_page += 1

    items = [
        map_deal_bill_item(item)
        for item in raw_items
        if isinstance(item, dict)
    ]
    truncated = fetch_all and fetched_pages < page_count
    return {
        "ok": True,
        "startDate": start,
        "endDate": end_inclusive,
        "queryEndDate": body["endDate"],
        "dateType": resolved_date_type,
        "saleType": resolved_sale_type,
        "keyWord": (key_word or "").strip() or None,
        "currentPage": page,
        "pageSize": size,
        "pageCount": page_count,
        "recordCount": record_count,
        "returnedCount": len(items),
        "fetchAll": fetch_all,
        "fetchedPages": fetched_pages,
        "truncated": truncated,
        "roomFieldsMasked": True,
        "stats": summarize_stat_map(first.get("statMap")),
        "items": items,
        "note": "楼盘名已去掉栋座房号；不返回地址、电话、证件和客户业主姓名。",
    }


def register_tools(target: MCPServer) -> None:
    @target.tool()
    async def search_erp_deal_reports(
        start_date: str | None = None,
        end_date: str | None = None,
        date_type: str | None = None,
        sale_type: str | None = None,
        key_word: str | None = None,
        current_page: int = 1,
        page_size: int = 50,
        fetch_all: bool = False,
    ) -> dict:
        """查询成交报告列表，供内部成交数据分析。

        默认查当月、按成交日。end_date 含当日。
        返回成交价、面积、户型、佣金、业绩、部门与成交人。
        楼盘名去掉栋座房号；不返回地址、电话、证件、客户业主姓名。
        fetch_all=true 时最多连续取 10 页。
        """
        return await search_deal_reports(
            start_date=start_date,
            end_date=end_date,
            date_type=date_type,
            sale_type=sale_type,
            key_word=key_word,
            current_page=current_page,
            page_size=page_size,
            fetch_all=fetch_all,
        )
