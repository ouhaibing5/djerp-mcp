from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

from dj_website_qa_mcp.config import (
    DEFAULT_LIST_LANGUAGE,
    DEFAULT_LIST_STATUS,
    DEFAULT_LIST_TREE_TYPE,
    Settings,
    get_settings,
)
from dj_website_qa_mcp.erp.client import ErpClient

SHANGHAI = ZoneInfo("Asia/Shanghai")
_TAG_RE = re.compile(r"<[^>]+>")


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


def today_shanghai() -> str:
    return datetime.now(SHANGHAI).strftime("%Y-%m-%d")


def ensure_html_content(content: str) -> str:
    """若正文已是 HTML 则原样返回，否则包一层 <p>。"""
    text = (content or "").strip()
    if not text:
        return "<p></p>"
    lowered = text.lower()
    if "<p" in lowered or "<div" in lowered or "<br" in lowered or "<ul" in lowered:
        return text
    # 简单换行转段落
    paragraphs = [p.strip() for p in text.split("\n") if p.strip()]
    if not paragraphs:
        return f"<p>{text}</p>"
    return "".join(f"<p>{p}</p>" for p in paragraphs)


def strip_html(text: str) -> str:
    return re.sub(r"\s+", " ", _TAG_RE.sub("", text or "")).strip()


def build_save_body(
    *,
    title: str,
    content: str,
    settings: Settings,
    id: str = "",
    sectitle: str = "",
    keywords: str = "",
    meta_description: str = "",
    description: str = "",
    publish_date: str | None = None,
    status: int = 1,
    language: str = "cn",
    is_top: int = 0,
    programa_item_id: str | None = None,
) -> dict:
    programa_id = (programa_item_id or settings.dj_website_programa_item_id).strip()
    return {
        "id": id or "",
        "title": title.strip(),
        "sectitle": sectitle or "",
        "publishDate": publish_date or today_shanghai(),
        "keywords": keywords or "",
        "metaDescription": meta_description or "",
        "description": description or "",
        "content": ensure_html_content(content),
        "status": status,
        "language": language or "cn",
        "isTop": is_top,
        "programaItem": {"id": programa_id},
        "materialArr": [],
    }


def build_list_body(
    *,
    settings: Settings,
    programa_item_id: str | None = None,
    status: str | int | None = None,
    current_page: int = 1,
    page_size: int = 200,
    tree_type: str = DEFAULT_LIST_TREE_TYPE,
    language: str = DEFAULT_LIST_LANGUAGE,
) -> dict:
    """对齐官网 listData 请求体：id=栏目ID，status 默认 2（已发布）。"""
    programa_id = (programa_item_id or settings.dj_website_programa_item_id).strip()
    status_value = DEFAULT_LIST_STATUS if status is None else str(status)
    return {
        "status": status_value,
        "id": programa_id,
        "treeType": tree_type or DEFAULT_LIST_TREE_TYPE,
        "language": language or DEFAULT_LIST_LANGUAGE,
        "currentPage": max(1, int(current_page)),
        "pageSize": max(1, min(int(page_size), 500)),
    }


def summarize_item(item: dict[str, Any], *, include_content: bool = False) -> dict[str, Any]:
    content = item.get("content") or ""
    plain = strip_html(content)
    row: dict[str, Any] = {
        "id": item.get("id"),
        "title": item.get("title"),
        "sectitle": item.get("sectitle"),
        "keywords": item.get("keywords"),
        "metaDescription": item.get("metaDescription"),
        "publishDate": item.get("publishDate"),
        "status": item.get("status"),
        "isTop": item.get("isTop"),
        "idx": item.get("idx"),
        "staticHtmlUrl": item.get("staticHtmlUrl"),
        "createTime": item.get("createTime"),
        "lastUpdateTime": item.get("lastUpdateTime"),
        "contentPreview": plain[:180] + ("…" if len(plain) > 180 else ""),
    }
    if include_content:
        row["content"] = content
    return row


def filter_items_by_keyword(
    items: list[dict[str, Any]],
    keyword: str | None,
) -> list[dict[str, Any]]:
    """按标题/副标题/关键词本地过滤，便于新建前查重。"""
    key = (keyword or "").strip().lower()
    if not key:
        return items
    matched: list[dict[str, Any]] = []
    for item in items:
        hay = " ".join(
            str(item.get(field) or "")
            for field in ("title", "sectitle", "keywords", "metaDescription")
        ).lower()
        if key in hay:
            matched.append(item)
    return matched


def find_title_duplicates(
    items: list[dict[str, Any]],
    title: str | None,
) -> list[dict[str, Any]]:
    """标题完全相同或互相包含时视为疑似重复。"""
    needle = (title or "").strip().lower()
    if not needle:
        return []
    hits: list[dict[str, Any]] = []
    for item in items:
        existing = str(item.get("title") or "").strip().lower()
        if not existing:
            continue
        if existing == needle or needle in existing or existing in needle:
            hits.append(item)
    return hits
