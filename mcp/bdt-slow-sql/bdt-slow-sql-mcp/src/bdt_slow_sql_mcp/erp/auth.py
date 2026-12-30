"""鼎尖 ERP 第三方签名鉴权（对齐《第三方接口规范》/ dj-website-qa-mcp）。"""

from __future__ import annotations

import hashlib
import time
from typing import Mapping


def build_signature(
    *,
    secret: str,
    third_timestamp: str,
    third_cu_id: str,
    third_user_id: str,
    third_dc: str,
    api_path: str,
) -> str:
    """将 secret/timestamp/cuId/userId/dc/apiPath 字典序排序后拼接，再做 SHA1 hex。"""
    parts = [
        secret,
        third_timestamp,
        third_cu_id,
        third_user_id,
        third_dc,
        api_path,
    ]
    parts.sort()
    return hashlib.sha1("".join(parts).encode("utf-8")).hexdigest()


def build_auth_headers(
    *,
    secret: str,
    third_cu_id: str,
    third_user_id: str,
    third_dc: str,
    api_path: str,
    timestamp_ms: str | None = None,
    auth_mode: str = "tenant",
    content_type: str = "application/json;charset=UTF-8",
) -> dict[str, str]:
    """生成第三方开放接口所需请求头（无需 Cookie / Bearer）。

    auth_mode:
      - tenant: 使用加盟客户 thirdSecret（默认，与 dj_website_qa 相同）
      - personKey: 使用人员 personApiSecret，并带 thirdAuthMode=personKey
    """
    third_timestamp = timestamp_ms or str(int(time.time() * 1000))
    signature = build_signature(
        secret=secret,
        third_timestamp=third_timestamp,
        third_cu_id=third_cu_id,
        third_user_id=third_user_id,
        third_dc=third_dc,
        api_path=api_path,
    )
    headers = {
        "thirdtimestamp": third_timestamp,
        "thirdCuId": third_cu_id,
        "thirdUserId": third_user_id,
        "thirdDc": third_dc,
        "djthirdsign": signature,
        "content-type": content_type,
        "accept": "application/json, text/plain, */*",
        "X-Requested-With": "XMLHttpRequest",
    }
    mode = (auth_mode or "tenant").strip().lower()
    if mode in {"personkey", "person_key", "person"}:
        headers["thirdAuthMode"] = "personKey"
    return headers


def require_config(values: Mapping[str, str | None], keys: list[str]) -> None:
    missing = [key for key in keys if not (values.get(key) or "").strip()]
    if missing:
        raise ValueError("缺少 ERP 第三方凭证，请配置环境变量: " + ", ".join(missing))
