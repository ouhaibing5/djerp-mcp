from __future__ import annotations

import asyncio
from collections import Counter
from typing import Any

from mcp.server.mcpserver import MCPServer

from dj_lead_analysis_mcp.config import MAX_FOLLOW_ENRICH
from dj_lead_analysis_mcp.context import (
    build_list_follows_body,
    build_list_leads_body,
    classify_lead_status,
    extract_page,
    get_context,
    summarize_follow,
    summarize_lead,
)

mcp = MCPServer("dj_lead_analysis")


@mcp.tool()
async def list_leads(
    start_day: str,
    end_day: str,
    current_page: int = 1,
    page_size: int = 100,
    date_type: str = "createDate",
    customer_status: str | None = None,
    from_type: str | None = None,
    key: str | None = None,
    follow_person_id: str | None = None,
    fetch_all_pages: bool = False,
    max_pages: int = 20,
) -> dict:
    """按周期查询鼎尖 SaaS 销售线索（商机）列表。

    对应第三方接口 projectm/projectCustomer/listData（签名鉴权，无 Cookie）。
    start_day / end_day：YYYY-MM-DD（含端点；工具会把 endDay 转为开区间 +1 天）。
    date_type：createDate（创建日，默认）/ followDate（最后跟进日）/ overDate。
    customer_status 可选：FOLLOWING / DEALED / COMMONCUSTOMER / INVALID 等。
    fetch_all_pages=true 时自动翻页合并（受 max_pages 限制）。
    """
    if not (start_day or "").strip() or not (end_day or "").strip():
        raise ValueError("start_day / end_day 不能为空，格式 YYYY-MM-DD")

    ctx = get_context()
    all_items: list[dict[str, Any]] = []
    page = max(1, int(current_page))
    pages_fetched = 0
    last_page_meta: dict[str, Any] = {}

    while True:
        body = build_list_leads_body(
            start_day=start_day,
            end_day=end_day,
            current_page=page,
            page_size=page_size,
            date_type=date_type,
            customer_status=customer_status,
            from_type=from_type,
            key=key,
            follow_person_id=follow_person_id,
        )
        result = await ctx.client.list_leads(body)
        meta = extract_page(result)
        last_page_meta = meta
        page_items = [summarize_lead(x) for x in meta["items"]]
        all_items.extend(page_items)
        pages_fetched += 1

        if not fetch_all_pages:
            break
        page_count = int(meta.get("pageCount") or 1)
        if page >= page_count or pages_fetched >= max(1, int(max_pages)):
            break
        page += 1

    status_counter = Counter(classify_lead_status(x) for x in all_items)
    from_counter = Counter(
        str(x.get("fromTypeName") or x.get("fromType") or "未知") for x in all_items
    )
    level_counter = Counter(str(x.get("customerLevel") or "未知") for x in all_items)

    return {
        "ok": True,
        "api": ctx.settings.lead_list_api,
        "startDay": start_day[:10],
        "endDay": end_day[:10],
        "dateType": date_type,
        "currentPage": last_page_meta.get("currentPage", current_page),
        "pageSize": last_page_meta.get("pageSize", page_size),
        "pageCount": last_page_meta.get("pageCount"),
        "recordCount": last_page_meta.get("recordCount"),
        "pagesFetched": pages_fetched,
        "returnedCount": len(all_items),
        "statusBuckets": dict(status_counter),
        "fromTypeBuckets": dict(from_counter),
        "levelBuckets": dict(level_counter),
        "items": all_items,
    }


@mcp.tool()
async def list_lead_follows(
    customer_id: str,
    current_page: int = 1,
    page_size: int = 100,
    fetch_all_pages: bool = True,
    max_pages: int = 10,
) -> dict:
    """按线索 ID 查询跟进记录。

    对应第三方接口 projectm/pmCustomerFollow/listData。
    customer_id 为线索（Customer）主键，来自 list_leads 返回的 id。
    """
    if not (customer_id or "").strip():
        raise ValueError("customer_id 不能为空")

    ctx = get_context()
    all_items: list[dict[str, Any]] = []
    page = max(1, int(current_page))
    pages_fetched = 0
    last_page_meta: dict[str, Any] = {}

    while True:
        body = build_list_follows_body(
            customer_id=customer_id,
            current_page=page,
            page_size=page_size,
        )
        result = await ctx.client.list_follows(body)
        meta = extract_page(result)
        last_page_meta = meta
        all_items.extend(summarize_follow(x) for x in meta["items"])
        pages_fetched += 1
        if not fetch_all_pages:
            break
        page_count = int(meta.get("pageCount") or 1)
        if page >= page_count or pages_fetched >= max(1, int(max_pages)):
            break
        page += 1

    return {
        "ok": True,
        "api": ctx.settings.lead_follow_api,
        "customerId": customer_id.strip(),
        "currentPage": last_page_meta.get("currentPage", current_page),
        "pageSize": last_page_meta.get("pageSize", page_size),
        "pageCount": last_page_meta.get("pageCount"),
        "recordCount": last_page_meta.get("recordCount"),
        "pagesFetched": pages_fetched,
        "returnedCount": len(all_items),
        "items": all_items,
    }


@mcp.tool()
async def fetch_leads_with_follows(
    start_day: str,
    end_day: str,
    date_type: str = "createDate",
    page_size: int = 100,
    max_lead_pages: int = 10,
    enrich_follows: bool = True,
    only_non_converted: bool = True,
    max_enrich: int = MAX_FOLLOW_ENRICH,
    follow_page_size: int = 50,
) -> dict:
    """拉取某周期线索并可选批量补齐跟进记录，供转化失败分析。

    only_non_converted=true（默认）时，仅对未成交线索拉跟进，节省调用。
    max_enrich 限制补齐跟进的线索数，默认 80。
    """
    listed = await list_leads(
        start_day=start_day,
        end_day=end_day,
        current_page=1,
        page_size=page_size,
        date_type=date_type,
        fetch_all_pages=True,
        max_pages=max_lead_pages,
    )
    leads: list[dict[str, Any]] = list(listed.get("items") or [])
    converted = [x for x in leads if x.get("converted")]
    open_leads = [x for x in leads if not x.get("converted")]
    targets = open_leads if only_non_converted else leads
    targets = targets[: max(0, int(max_enrich))]

    follow_map: dict[str, list[dict[str, Any]]] = {}
    enrich_errors: list[dict[str, str]] = []

    if enrich_follows and targets:
        sem = asyncio.Semaphore(4)

        async def _one(lead: dict[str, Any]) -> None:
            cid = str(lead.get("id") or "")
            if not cid:
                return
            async with sem:
                try:
                    fol = await list_lead_follows(
                        customer_id=cid,
                        current_page=1,
                        page_size=follow_page_size,
                        fetch_all_pages=True,
                        max_pages=5,
                    )
                    follow_map[cid] = list(fol.get("items") or [])
                except Exception as exc:  # noqa: BLE001
                    enrich_errors.append({"customerId": cid, "error": str(exc)[:200]})

        await asyncio.gather(*[_one(x) for x in targets])

    bundled: list[dict[str, Any]] = []
    for lead in leads:
        cid = str(lead.get("id") or "")
        row = dict(lead)
        if cid in follow_map:
            follows = follow_map[cid]
            row["followCount"] = len(follows)
            row["follows"] = follows
            row["followTypeBuckets"] = dict(
                Counter(str(f.get("followTypeName") or f.get("followType") or "未知") for f in follows)
            )
        elif only_non_converted and lead.get("converted"):
            row["followCount"] = None
            row["follows"] = []
        bundled.append(row)

    # 粗粒度未转化信号（供 Skill 引用，非最终结论）
    signals: Counter[str] = Counter()
    for lead in bundled:
        if lead.get("converted"):
            continue
        status = str(lead.get("customerStatus") or "")
        follows = lead.get("follows") if isinstance(lead.get("follows"), list) else None
        last_content = str(lead.get("lastFollowContent") or "")
        no_follow_day = lead.get("noFollowDay")
        if status == "INVALID":
            signals["status_invalid"] += 1
        if follows is not None and len(follows) == 0 and not last_content:
            signals["no_follow_record"] += 1
        if isinstance(no_follow_day, (int, float)) and no_follow_day >= 7:
            signals["silent_7d_plus"] += 1
        if follows is not None and len(follows) == 1:
            signals["only_one_follow"] += 1
        joined = " ".join(
            [
                last_content,
                *[str(f.get("description") or "") for f in (follows or [])],
            ]
        )
        low = joined.lower()
        if any(k in joined for k in ("同行", "竞品", "已有系统", "用着其他", "不换")):
            signals["competitor_or_incumbent"] += 1
        if any(k in joined for k in ("价格", "太贵", "预算", "费用", "报价")):
            signals["price_objection"] += 1
        if any(k in joined for k in ("作废", "无效", "空号", "打不通", "停机")):
            signals["invalid_contact"] += 1
        if any(k in joined for k in ("不考虑", "不需要", "以后再说", "暂缓", "没兴趣")):
            signals["no_demand"] += 1
        if "微信" in joined and any(k in joined for k in ("不回", "未回", "没回")):
            signals["wechat_no_reply"] += 1
        if low and not any(
            k in joined
            for k in ("同行", "价格", "作废", "不考虑", "不需要", "微信")
        ):
            pass

    return {
        "ok": True,
        "startDay": start_day[:10],
        "endDay": end_day[:10],
        "dateType": date_type,
        "leadRecordCount": listed.get("recordCount"),
        "leadReturnedCount": len(leads),
        "convertedCount": len(converted),
        "openCount": len(open_leads),
        "enrichedFollowCount": len(follow_map),
        "enrichErrors": enrich_errors,
        "statusBuckets": listed.get("statusBuckets"),
        "fromTypeBuckets": listed.get("fromTypeBuckets"),
        "levelBuckets": listed.get("levelBuckets"),
        "nonConvertedSignals": dict(signals),
        "items": bundled,
    }


def run() -> None:
    mcp.run(transport="stdio")
