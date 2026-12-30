from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from dj_lead_analysis_mcp.config import (
    DEFAULT_DATE_TYPE,
    DEFAULT_PAGE_SIZE,
    MAX_PAGE_SIZE,
    Settings,
    get_settings,
)
from dj_lead_analysis_mcp.erp.client import ErpClient

SHANGHAI = ZoneInfo("Asia/Shanghai")

# 未转化：跟进中 / 公客 / 无效 等；已成交单独统计
NON_CONVERTED_STATUS = {
    "FOLLOWING",
    "COMMONCUSTOMER",
    "BASECUSTOMER",
    "INVALID",
    "NOBODYFOLLOW",
}
CONVERTED_STATUS = {"DEALED", "SIGNED"}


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


def _enum_value(obj: Any) -> str:
    if obj is None:
        return ""
    if isinstance(obj, dict):
        return str(obj.get("value") or obj.get("name") or "")
    return str(obj)


def _enum_name(obj: Any) -> str:
    if obj is None:
        return ""
    if isinstance(obj, dict):
        return str(obj.get("name") or obj.get("value") or "")
    return str(obj)


def _nested_name(obj: Any, *keys: str) -> str:
    cur: Any = obj
    for key in keys:
        if not isinstance(cur, dict):
            return ""
        cur = cur.get(key)
    if isinstance(cur, dict):
        return str(cur.get("name") or cur.get("displayName") or cur.get("id") or "")
    return str(cur or "")


def clamp_page_size(page_size: int, *, default: int = DEFAULT_PAGE_SIZE) -> int:
    try:
        n = int(page_size)
    except (TypeError, ValueError):
        n = default
    return max(1, min(n, MAX_PAGE_SIZE))


def exclusive_end_day(end_day: str) -> str:
    """列表 endDay 多为开区间（createTime < endDay），把用户含当日的结束日 +1。"""
    d = datetime.strptime(end_day[:10], "%Y-%m-%d").date()
    return (d + timedelta(days=1)).isoformat()


def build_list_leads_body(
    *,
    start_day: str,
    end_day: str,
    current_page: int = 1,
    page_size: int = DEFAULT_PAGE_SIZE,
    date_type: str = DEFAULT_DATE_TYPE,
    sort_name: str = "lastFollowDate",
    sort_order: str = "desc",
    query_quota: bool = True,
    customer_status: str | None = None,
    from_type: str | None = None,
    key: str | None = None,
    follow_person_id: str | None = None,
) -> dict[str, Any]:
    body: dict[str, Any] = {
        "startDay": start_day[:10],
        "endDay": exclusive_end_day(end_day),
        "dateType": (date_type or DEFAULT_DATE_TYPE).strip() or DEFAULT_DATE_TYPE,
        "currentPage": max(1, int(current_page)),
        "pageSize": clamp_page_size(page_size),
        "sortname": sort_name or "lastFollowDate",
        "sortorder": sort_order or "desc",
        "queryQuota": "YES" if query_quota else "",
        "cuID": "",
        "isCheckAll": "",
        "sourceType": "",
    }
    if customer_status:
        body["customerStatus"] = customer_status.strip()
    if from_type:
        body["fromType"] = from_type.strip()
    if key:
        body["key"] = key.strip()
    if follow_person_id:
        body["followId"] = follow_person_id.strip()
    return body


def build_list_follows_body(
    *,
    customer_id: str,
    current_page: int = 1,
    page_size: int = 100,
) -> dict[str, Any]:
    return {
        "customerId": customer_id.strip(),
        "currentPage": max(1, int(current_page)),
        "pageSize": clamp_page_size(page_size),
        # 兼容部分历史入参命名
        "currPage": max(1, int(current_page)),
    }


def summarize_lead(item: dict[str, Any]) -> dict[str, Any]:
    status_val = _enum_value(item.get("customerStatus"))
    status_name = (
        str(item.get("customerStatusStr") or "").strip()
        or _enum_name(item.get("customerStatus"))
    )
    return {
        "id": item.get("id"),
        "name": item.get("name"),
        "fullName": item.get("fullName"),
        "number": item.get("number"),
        "cityName": item.get("cityName"),
        "customerStatus": status_val,
        "customerStatusName": status_name,
        "customerLevel": _enum_value(item.get("customerLevel"))
        or _enum_name(item.get("customerLevel")),
        "fromType": _enum_value(item.get("fromType")),
        "fromTypeName": _enum_name(item.get("fromType")),
        "followPersonId": (item.get("followPerson") or {}).get("id")
        if isinstance(item.get("followPerson"), dict)
        else None,
        "followPersonName": _nested_name(item, "followPerson"),
        "creatorName": _nested_name(item, "creator"),
        "orgName": _nested_name(item, "org"),
        "controlUnitName": _nested_name(item, "controlUnit"),
        "createTime": item.get("createTime"),
        "cooperativeDate": item.get("cooperativeDate"),
        "lastFollowDate": item.get("lastFollowDate"),
        "lastFollowContent": item.get("lastFollowContent"),
        "noFollowDay": item.get("noFollowDay"),
        "followDay": item.get("followDay"),
        "followHour": item.get("followHour"),
        "remark": item.get("remark"),
        "assignType": _enum_name(item.get("assignType")),
        "oldUseSystem": _enum_name(item.get("oldUseSystem")),
        "hasQuota": bool(item.get("quotaData")),
        "converted": status_val in CONVERTED_STATUS,
    }


def summarize_follow(item: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": item.get("id"),
        "createTime": item.get("createTime"),
        "description": item.get("description"),
        "followType": _enum_value(item.get("followType")),
        "followTypeName": _enum_name(item.get("followType")),
        "creatorName": _nested_name(item, "creator"),
        "orgName": _nested_name(item, "org"),
        "customerId": (item.get("customer") or {}).get("id")
        if isinstance(item.get("customer"), dict)
        else None,
        "customerName": _nested_name(item, "customer"),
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


def classify_lead_status(summary: dict[str, Any]) -> str:
    status = str(summary.get("customerStatus") or "")
    if status in CONVERTED_STATUS:
        return "converted"
    if status == "INVALID":
        return "invalid"
    if status in NON_CONVERTED_STATUS or status:
        return "open"
    return "unknown"
