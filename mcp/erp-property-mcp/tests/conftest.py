"""测试公共配置（对齐 .env.example）。"""

from __future__ import annotations

import pytest

from erp_property_mcp.config import Settings

# 与 mcp/erp-property-mcp/.env.example 保持一致
EXAMPLE_ERP_ENV: dict[str, str] = {
    "ERP_BASE_URL": "https://s.dingjianyun.com/dingjian/",
    "ERP_SECRET": "1a03c0d97e0bef1",
    "ERP_CU_ID": "337c63b6-fe59-4dd3-a836-e22d8ba55d6b",
    "ERP_USER_ID": "73a3bc23-b170-4aaa-8e62-85b31fdef66c",
    "ERP_DC": "dcm_other19*6836",
}

LIST_STATUS_API = "broker/roomListing/listStatus"


@pytest.fixture
def example_settings() -> Settings:
    return Settings(**EXAMPLE_ERP_ENV)
