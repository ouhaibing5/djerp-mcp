from __future__ import annotations

import pytest

from erp_mcp.config import Settings
from erp_mcp.erp.client import ErpClient
from erp_mcp.property.services.sync import build_list_request_body

from conftest import example_settings  # noqa: F401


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
