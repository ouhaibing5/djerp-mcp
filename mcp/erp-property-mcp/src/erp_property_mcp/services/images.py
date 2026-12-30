from __future__ import annotations

from typing import Any

from erp_property_mcp.config import Settings
from erp_property_mcp.db.repository import Repository
from erp_property_mcp.erp.client import ErpClient
from erp_property_mcp.mappers import today_shanghai

# 鼎尖 imageType → 报告友好标签
IMAGE_TYPE_LABELS: dict[str, str] = {
    "UNITFIGURE": "户型图",
    "ROOMFIGURE": "室内图",
    "ROOMVIDEO": "视频",
    "ROOM3D": "3D",
}


def build_image_full_url(url: str | None, *, cdn_base: str) -> str | None:
    """相对路径拼 CDN；已是 http(s) 则原样返回。"""
    if not url or not str(url).strip():
        return None
    raw = str(url).strip()
    if raw.startswith("http://") or raw.startswith("https://"):
        return raw
    base = cdn_base.rstrip("/") + "/"
    return base + raw.lstrip("/")


def map_image_item(item: dict[str, Any], *, cdn_base: str) -> dict[str, Any]:
    """原始图片项 → 报告友好精简结构（去掉上传人敏感信息）。"""
    image_type = str(item.get("imageType") or "")
    enum_str = str(item.get("listingImageTypeEnumStr") or "").strip()
    label = enum_str or IMAGE_TYPE_LABELS.get(image_type) or image_type or "图片"
    relative_url = item.get("url")
    video_cover = item.get("videoCoverPath")
    return {
        "id": item.get("id"),
        "name": item.get("name"),
        "url": relative_url,
        "fullUrl": build_image_full_url(relative_url, cdn_base=cdn_base),
        "imageType": image_type or None,
        "label": label,
        "listingImageTypeEnum": item.get("listingImageTypeEnum"),
        "listingImageTypeEnumStr": enum_str or None,
        "isCover": bool(item.get("isCover")),
        "sort": item.get("sort"),
        "checkResult": item.get("checkResult"),
        "checkResultStr": item.get("checkResultStr"),
        "fileSize": item.get("fileSize"),
        "createTime": item.get("createTime"),
        "upLoadTime": item.get("upLoadTime"),
        "videoCoverPath": video_cover,
        "videoCoverFullUrl": build_image_full_url(video_cover, cdn_base=cdn_base),
        "insideView": item.get("insideView"),
    }


def _extract_page(payload: dict[str, Any]) -> dict[str, Any]:
    data = payload.get("data") or {}
    if not isinstance(data, dict):
        return {}
    page = data.get("DATA")
    return page if isinstance(page, dict) else {}


async def fetch_listing_images(
    *,
    settings: Settings,
    repo: Repository,
    client: ErpClient,
    room_listing_id: str | None = None,
    number: str | None = None,
    current_page: int = 1,
    include_video: bool = True,
    max_items: int | None = 12,
) -> dict[str, Any]:
    """按房源 ID（或编号解析）拉取图片列表，供房源报告插图使用。"""
    listing_id = (room_listing_id or "").strip() or None
    listing_number = (number or "").strip() or None
    resolved_number: str | None = None

    if not listing_id and not listing_number:
        return {
            "ok": False,
            "error": "请提供 roomListingId 或 number（房源编号）",
        }

    if not listing_id and listing_number:
        row = repo.get_listing_by_number(
            scope_key=settings.scope_key,
            number=listing_number,
            synced_date=today_shanghai(),
        )
        if row is None:
            row = repo.get_listing_by_number(
                scope_key=settings.scope_key,
                number=listing_number,
            )
        if row is None:
            return {
                "ok": False,
                "error": f"本地缓存未找到编号 {listing_number}，请先 sync_erp_listings 或直接传 roomListingId",
                "number": listing_number,
            }
        listing_id = row.id
        resolved_number = row.number

    assert listing_id is not None

    if listing_id and not resolved_number:
        cached = repo.get_listing_by_id(scope_key=settings.scope_key, listing_id=listing_id)
        if cached is not None:
            resolved_number = cached.number

    payload = await client.get_room_img(
        {
            "roomListingId": listing_id,
            "currentPage": max(current_page, 1),
        }
    )
    page = _extract_page(payload)
    raw_items = page.get("items") or []
    if not isinstance(raw_items, list):
        raw_items = []

    cdn_base = settings.erp_image_cdn_base
    mapped: list[dict[str, Any]] = []
    for raw in raw_items:
        if not isinstance(raw, dict):
            continue
        image_type = str(raw.get("imageType") or "")
        if not include_video and image_type == "ROOMVIDEO":
            continue
        mapped.append(map_image_item(raw, cdn_base=cdn_base))

    # 封面优先，再按 sort
    mapped.sort(key=lambda x: (0 if x.get("isCover") else 1, x.get("sort") if x.get("sort") is not None else 999))

    truncated = False
    if max_items is not None and max_items > 0 and len(mapped) > max_items:
        mapped = mapped[:max_items]
        truncated = True

    cover = next((i for i in mapped if i.get("isCover") and i.get("fullUrl")), None)
    if cover is None and mapped:
        cover = next((i for i in mapped if i.get("fullUrl")), mapped[0])

    type_counts: dict[str, int] = {}
    for item in mapped:
        key = str(item.get("imageType") or "UNKNOWN")
        type_counts[key] = type_counts.get(key, 0) + 1

    record_count = page.get("recordCount")
    try:
        record_count_int = int(record_count) if record_count is not None else len(raw_items)
    except (TypeError, ValueError):
        record_count_int = len(raw_items)

    return {
        "ok": True,
        "roomListingId": listing_id,
        "number": resolved_number or listing_number,
        "recordCount": record_count_int,
        "returnedCount": len(mapped),
        "truncated": truncated,
        "includeVideo": include_video,
        "imageCdnBase": cdn_base.rstrip("/") + "/",
        "typeCounts": type_counts,
        "coverImageUrl": (cover or {}).get("fullUrl"),
        "gallery": mapped,
        "currentPage": page.get("currentPage") or current_page,
        "pageCount": page.get("pageCount"),
    }
