"""签名与列表/查重单测。"""

from __future__ import annotations

import hashlib

from dj_website_qa_mcp.config import LIST_API_PATH, SAVE_API_PATH
from dj_website_qa_mcp.context import (
    build_list_body,
    build_save_body,
    ensure_html_content,
    filter_items_by_keyword,
    find_title_duplicates,
    summarize_item,
)
from dj_website_qa_mcp.erp.auth import build_auth_headers, build_signature


def test_build_signature_sorted_sha1() -> None:
    secret = "secret"
    timestamp = "1700000000000"
    cu_id = "cu"
    user_id = "user"
    dc = "dc"
    api_path = SAVE_API_PATH

    parts = [secret, timestamp, cu_id, user_id, dc, api_path]
    parts.sort()
    expected = hashlib.sha1("".join(parts).encode("utf-8")).hexdigest()

    actual = build_signature(
        secret=secret,
        third_timestamp=timestamp,
        third_cu_id=cu_id,
        third_user_id=user_id,
        third_dc=dc,
        api_path=api_path,
    )
    assert actual == expected
    assert len(actual) == 40


def test_list_api_path_for_sign() -> None:
    assert LIST_API_PATH == "projectm/projectmDataItem/listData"
    headers = build_auth_headers(
        secret="s",
        third_cu_id="cu",
        third_user_id="u",
        third_dc="dc",
        api_path=LIST_API_PATH,
        timestamp_ms="123",
    )
    assert "Authorization" not in headers
    assert headers["djthirdsign"] == build_signature(
        secret="s",
        third_timestamp="123",
        third_cu_id="cu",
        third_user_id="u",
        third_dc="dc",
        api_path=LIST_API_PATH,
    )


def test_ensure_html_content() -> None:
    assert ensure_html_content("<p>已有</p>") == "<p>已有</p>"
    assert ensure_html_content("一行") == "<p>一行</p>"
    assert "<p>a</p><p>b</p>" == ensure_html_content("a\nb")


class _FakeSettings:
    dj_website_programa_item_id = "fa910000-0000-4000-8000-000000000001"


def test_build_save_body_defaults() -> None:
    body = build_save_body(
        title="问：如何开通？",
        content="联系商务顾问开通。",
        settings=_FakeSettings(),  # type: ignore[arg-type]
        keywords="开通,商务",
    )
    assert body["title"] == "问：如何开通？"
    assert body["content"].startswith("<p>")
    assert body["programaItem"]["id"].startswith("fa910000")
    assert body["status"] == 1
    assert body["materialArr"] == []
    assert body["id"] == ""


def test_build_list_body_matches_website_curl() -> None:
    body = build_list_body(settings=_FakeSettings())  # type: ignore[arg-type]
    assert body == {
        "status": "2",
        "id": "fa910000-0000-4000-8000-000000000001",
        "treeType": "MULTIPLEDATA",
        "language": "Chinese",
        "currentPage": 1,
        "pageSize": 200,
    }


def test_filter_and_duplicate_title() -> None:
    items = [
        {"id": "1", "title": "鼎尖软件主要是做什么的？", "keywords": "ERP"},
        {"id": "2", "title": "鼎尖系统支持哪些部署方式", "keywords": "SaaS"},
    ]
    assert len(filter_items_by_keyword(items, "部署")) == 1
    dups = find_title_duplicates(items, "鼎尖软件主要是做什么的")
    assert len(dups) == 1
    assert dups[0]["id"] == "1"
    row = summarize_item(
        {"id": "1", "title": "t", "content": "<p>你好世界</p>", "status": 2},
        include_content=False,
    )
    assert row["contentPreview"] == "你好世界"
    assert "content" not in row


def test_default_staticize_url() -> None:
    from dj_website_qa_mcp.config import DEFAULT_STATICIZE_URL

    assert "staticHtmlNew" in DEFAULT_STATICIZE_URL
    assert "scope=khwd" in DEFAULT_STATICIZE_URL
