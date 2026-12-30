"""签名算法单测 + .env.example 凭证联调（对齐《第三方接口规范》）。"""

from __future__ import annotations

import hashlib

import pytest

from erp_property_mcp.config import Settings
from erp_property_mcp.erp.auth import build_auth_headers, build_signature
from erp_property_mcp.erp.client import ErpClient
from erp_property_mcp.services.sync import build_list_request_body

from conftest import EXAMPLE_ERP_ENV, LIST_STATUS_API, example_settings  # noqa: F401


def test_build_signature_matches_doc_java_example() -> None:
    """对齐文档 Java: secret,timestamp,cuId,userId,dc,apiurl 排序后 SHA1。"""
    secret = "secret"
    timestamp = "1700000000000"
    cu_id = "cu"
    user_id = "user"
    dc = "dc"
    api_path = LIST_STATUS_API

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


def test_build_auth_headers_with_env_example(example_settings: Settings) -> None:
    """请求头字段与文档一致，且 djthirdsign 可复算。"""
    timestamp = "1234567890"
    headers = build_auth_headers(
        secret=example_settings.erp_secret,
        third_cu_id=example_settings.erp_cu_id,
        third_user_id=example_settings.erp_user_id,
        third_dc=example_settings.erp_dc,
        api_path=LIST_STATUS_API,
        timestamp_ms=timestamp,
    )
    assert headers["thirdtimestamp"] == timestamp
    assert headers["thirdCuId"] == EXAMPLE_ERP_ENV["ERP_CU_ID"]
    assert headers["thirdUserId"] == EXAMPLE_ERP_ENV["ERP_USER_ID"]
    assert headers["thirdDc"] == EXAMPLE_ERP_ENV["ERP_DC"]
    assert headers["djthirdsign"] == build_signature(
        secret=example_settings.erp_secret,
        third_timestamp=timestamp,
        third_cu_id=example_settings.erp_cu_id,
        third_user_id=example_settings.erp_user_id,
        third_dc=example_settings.erp_dc,
        api_path=LIST_STATUS_API,
    )
    assert "thirdClientId" not in headers
    assert "Authorization" not in headers


@pytest.mark.asyncio
async def test_list_status_live_with_env_example(example_settings: Settings) -> None:
    """使用 .env.example 凭证调用 listStatus，验证第三方签名鉴权是否通过。"""
    client = ErpClient(example_settings)
    body = build_list_request_body(current_page=1, page_size=1)
    payload = await client.list_status(body)

    assert payload.get("resultType") == 1, (
        f"listStatus 失败: resultType={payload.get('resultType')} "
        f"resultMsg={payload.get('resultMsg')}"
    )
    status_count = (payload.get("data") or {}).get("statusCount") or {}
    assert "SALECOUNT" in status_count
