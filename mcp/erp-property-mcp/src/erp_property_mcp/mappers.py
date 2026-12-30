from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

SHANGHAI = ZoneInfo("Asia/Shanghai")


def today_shanghai() -> str:
    return datetime.now(SHANGHAI).strftime("%Y-%m-%d")


def years_ago_shanghai(years: int) -> str:
    """上海时区：向前推 N 年（处理 2/29）。"""
    today = datetime.now(SHANGHAI).date()
    try:
        start = today.replace(year=today.year - years)
    except ValueError:
        start = today.replace(year=today.year - years, day=28)
    return start.isoformat()


def tomorrow_shanghai() -> str:
    """成交接口 dealEndDate 多为 exclusive，用次日保证含今日。"""
    return (datetime.now(SHANGHAI).date() + timedelta(days=1)).isoformat()


def utc_now_iso() -> str:
    return datetime.now(ZoneInfo("UTC")).isoformat()


def map_listing_item(item: dict[str, Any], *, show_building_room: bool = False) -> dict[str, Any]:
    """列表项 → 查询友好结构（camelCase）。"""
    mapped: dict[str, Any] = {
        "id": item.get("id"),
        "number": item.get("number"),
        "price": item.get("price"),
        "rent": item.get("rent"),
        "buildArea": item.get("buildArea"),
        "gardenName": item.get("gardenName") or item.get("garden"),
        "areaName": item.get("areaName"),
        "listingTypeEng": item.get("listingTypeEng") or item.get("listingType"),
        "salePersonName": item.get("salePersonName") or item.get("saleCreatorName"),
        "lastFollowDate": item.get("lastFollowDate") or item.get("maxReceiveDate"),
        "decoration": item.get("decoration"),
        "takeLookCount": item.get("takeLookCount") or item.get("takeLookCount_30d"),
        "visitCount": item.get("visitCount") or item.get("viewCount_7d"),
    }
    if show_building_room:
        mapped["buildName"] = item.get("buildName")
        mapped["returnRoomNumber"] = item.get("returnRoomNumber")
        mapped["roomNumber"] = item.get("roomNumber")
        mapped["roomNumberStr"] = item.get("roomNumberStr")
    else:
        mapped["roomNumberStr"] = item.get("roomNumberStr")
    return mapped


def map_listing_row(row_payload_json: str, *, show_building_room: bool = False) -> dict[str, Any]:
    import json

    item = json.loads(row_payload_json)
    return map_listing_item(item, show_building_room=show_building_room)


def map_deal_item(item: dict[str, Any]) -> dict[str, Any]:
    """成交记录 → 报告友好结构（不含明文房号）。"""
    deal_person = item.get("dealPerson")
    sale_person_name = item.get("salePersonName")
    if not sale_person_name and isinstance(deal_person, dict):
        sale_person_name = deal_person.get("name")
    deal_org = item.get("dealOrg")
    deal_org_name = item.get("saleOrgName")
    if not deal_org_name and isinstance(deal_org, dict):
        deal_org_name = deal_org.get("name")

    return {
        "id": item.get("id"),
        "number": item.get("number"),
        "gardenId": item.get("gardenId"),
        "gardenName": item.get("gardenName"),
        "areaName": item.get("areaName"),
        "parentAreaName": item.get("parentAreaName"),
        "areaNameStr": item.get("areaNameStr"),
        "buildArea": item.get("buildArea"),
        "bedRoom": item.get("bedRoom"),
        "livingRoom": item.get("livingRoom"),
        "bathRoom": item.get("bathRoom"),
        "roomLayout": item.get("roomLayout"),
        "roomPatternName": item.get("roomPatternName"),
        "decoration": item.get("decoration"),
        "direction": item.get("direction"),
        "floorStr": item.get("floorStr"),
        "totalFloor": item.get("totalFloor"),
        "propertyType": item.get("propertyType"),
        "listingType": item.get("listingType"),
        "listingTypeStr": item.get("listingTypeStr"),
        "dealTime": item.get("dealTime"),
        "price": item.get("price"),
        "roomPrice": item.get("roomPrice"),
        "transactionPrice": item.get("transactionPrice"),
        "dealAvgPrice": item.get("dealAvgPrice"),
        "dealDuringTime": item.get("dealDuringTime"),
        "salePersonName": sale_person_name,
        "dealOrgName": deal_org_name,
        "photoNum": item.get("photoNum"),
        # 房号类字段仅返回脱敏占位，明确不可用于定位具体房屋
        "buildName": item.get("buildName"),
        "roomNumber": item.get("roomNumber"),
        "roomNumberStr": item.get("roomNumberStr"),
        "buildRoomNumber": item.get("buildRoomNumber"),
    }
