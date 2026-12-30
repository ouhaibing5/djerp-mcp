"""成交单分析字段整理与房号类脱敏。"""

from __future__ import annotations

import re
from datetime import datetime, timedelta
from typing import Any

from erp_mcp.property.desensitize import MASK_PLACEHOLDER
from erp_mcp.property.mappers import today_shanghai

DATE_TYPES = {"dealDate", "createDate", "calcDate"}
SALE_TYPES = {
    "SALE",
    "RENT",
    "AGENTSALE",
    "RENAME",
    "EXCLUSIVE",
    "BUY",
    "FINANCE",
    "AUCTION",
}
_GARDEN_ROOM_SUFFIX = re.compile(
    r"(?:"
    r"[0-9０-９]+[A-Za-z]?(?:栋|幢|座|号楼|阁|单元)"
    r"|(?:栋|幢|座|号楼|单元)"
    r"|[0-9０-９]{3,4}$"
    r").*$"
)
_STAT_KEYS = (
    "recordCount",
    "saleCount",
    "rentCount",
    "totalDealPrice",
    "totalCommiss",
    "totalPerformance",
    "chargeCommiss",
    "totalDeduct",
    "totalCusMargin",
    "mortgageCost",
)


def month_start_shanghai() -> str:
    today = datetime.strptime(today_shanghai(), "%Y-%m-%d").date()
    return today.replace(day=1).isoformat()


def exclusive_end_date(end_date: str) -> str:
    """成交单 endDate 为开区间，把用户含当日的结束日 +1 天。"""
    day = datetime.strptime(end_date[:10], "%Y-%m-%d").date()
    return (day + timedelta(days=1)).isoformat()


def resolve_date_type(value: str | None) -> str:
    raw = (value or "dealDate").strip()
    aliases = {
        "deal": "dealDate",
        "dealdate": "dealDate",
        "成交日": "dealDate",
        "create": "createDate",
        "createdate": "createDate",
        "创建日": "createDate",
        "calc": "calcDate",
        "calcdate": "calcDate",
        "结算日": "calcDate",
    }
    resolved = aliases.get(raw, raw)
    if resolved not in DATE_TYPES:
        raise ValueError("date_type 仅支持 dealDate、createDate、calcDate")
    return resolved


def resolve_sale_type(value: str | None) -> str | None:
    if value is None or not str(value).strip():
        return None
    raw = str(value).strip().upper()
    aliases = {"售": "SALE", "卖": "SALE", "租": "RENT", "租赁": "RENT"}
    resolved = aliases.get(str(value).strip(), raw)
    if resolved not in SALE_TYPES:
        raise ValueError("sale_type 仅支持 SALE/RENT 等成交类型")
    return resolved


def mask_garden_name(value: Any) -> str | None:
    text = str(value or "").strip()
    if not text:
        return None
    masked = _GARDEN_ROOM_SUFFIX.sub(MASK_PLACEHOLDER, text)
    return masked or MASK_PLACEHOLDER


def _person_name(node: Any) -> str | None:
    if isinstance(node, dict):
        name = str(node.get("name") or "").strip()
        return name or None
    return None


def _org_name(node: Any) -> str | None:
    if isinstance(node, dict):
        name = str(node.get("name") or "").strip()
        return name or None
    return None


def _source_name(node: Any) -> str | None:
    if isinstance(node, dict):
        name = str(node.get("name") or "").strip()
        return name or None
    return None


def map_deal_bill_item(item: dict[str, Any]) -> dict[str, Any]:
    """成交单 → 分析字段。楼盘名去栋座房号，不返回电话、证件、客户业主姓名。"""
    return {
        "id": item.get("id"),
        "number": item.get("number"),
        "saleType": item.get("saleType"),
        "saleTypeStr": item.get("saleTypeStr"),
        "gardenName": mask_garden_name(item.get("gardenName")),
        "dealDate": item.get("dealDate"),
        "createDate": item.get("createDate"),
        "dealTotalPrice": item.get("dealTotalPrice"),
        "unitPrice": item.get("unitPrice"),
        "buildArea": item.get("buildArea"),
        "roomLayout": item.get("roomLayout"),
        "roomPatternStr": item.get("roomPatternStr"),
        "propertyType": item.get("propertyType"),
        "dealOrgName": _org_name(item.get("dealOrg")),
        "dealPersonName": _person_name(item.get("dealPerson")),
        "ownCommiss": item.get("ownCommiss"),
        "cusCommiss": item.get("cusCommiss"),
        "performance": item.get("performance"),
        "chargeCommiss": item.get("chargeCommiss"),
        "taxes": item.get("taxes"),
        "auditStatusStr": item.get("auditStatusStr"),
        "calcStatusStr": item.get("calcStatusStr"),
        "chargeCommStatusStr": item.get("chargeCommStatusStr"),
        "customerSource": _source_name(item.get("customerSource")),
        "rentBeginDate": item.get("rentBeginDate"),
        "rentDeadLine": item.get("rentDeadLine"),
        "roomListingNumber": item.get("roomListingNumber"),
        "roomFieldsMasked": True,
    }


def summarize_stat_map(stat_map: Any) -> dict[str, Any]:
    if not isinstance(stat_map, dict):
        return {}
    summary: dict[str, Any] = {}
    for key in _STAT_KEYS:
        if key in stat_map:
            summary[key] = stat_map[key]
        upper = key.upper()
        if key not in summary and upper in stat_map:
            summary[key] = stat_map[upper]
    return summary
