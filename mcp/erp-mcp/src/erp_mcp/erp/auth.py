"""鼎尖 ERP 第三方签名鉴权（对齐《第三方接口规范》Java 示例）。"""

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
    client_id: str | None = None,
) -> dict[str, str]:
    """生成第三方开放接口所需请求头。client_id=PERSONKEY 时走人员密钥。"""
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
        "content-type": "application/json;charset=UTF-8",
        "accept": "application/json, text/plain, */*",
    }
    resolved_client_id = (client_id or "").strip()
    if resolved_client_id:
        headers["thirdClientId"] = resolved_client_id
    return headers


def require_config(values: Mapping[str, str | None], keys: list[str]) -> None:
    missing = [key for key in keys if not (values.get(key) or "").strip()]
    if missing:
        raise ValueError("缺少 ERP 第三方凭证，请配置环境变量: " + ", ".join(missing))
