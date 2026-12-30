from __future__ import annotations

import asyncio
import logging
import time
from typing import Any
from urllib.parse import urljoin

import httpx

from dj_website_qa_mcp.config import LIST_API_PATH, SAVE_API_PATH, Settings
from dj_website_qa_mcp.erp.auth import build_auth_headers

logger = logging.getLogger(__name__)


class ErpClient:
    """调用鼎尖第三方开放接口（签名鉴权，无需 Bearer Token）。"""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        settings.validate_credentials()

    def _url(self, api_path: str) -> str:
        base = self._settings.base_url
        return urljoin(base, f"{api_path}?djrqformat=pcjson")

    async def _post(self, api_path: str, body: dict[str, Any]) -> dict[str, Any]:
        last_error: Exception | None = None
        for attempt in range(3):
            headers = build_auth_headers(
                secret=self._settings.erp_secret,
                third_cu_id=self._settings.erp_cu_id,
                third_user_id=self._settings.erp_user_id,
                third_dc=self._settings.erp_dc,
                api_path=api_path,
            )
            try:
                async with httpx.AsyncClient(
                    timeout=self._settings.erp_timeout_seconds
                ) as client:
                    resp = await client.post(
                        self._url(api_path),
                        headers=headers,
                        json=body,
                    )
                if resp.status_code >= 400:
                    raise RuntimeError(
                        f"ERP HTTP {resp.status_code} {api_path}: {resp.text[:300]}"
                    )
                data = resp.json()
            except Exception as exc:  # noqa: BLE001
                last_error = exc
                await asyncio.sleep(0.6 * (attempt + 1))
                continue

            if not isinstance(data, dict):
                raise RuntimeError(f"ERP 返回非 JSON 对象: {type(data)}")

            # 903: QPS 限流，重签重试
            if data.get("resultType") in (903, "903"):
                last_error = RuntimeError(str(data.get("resultMsg") or "QPS限流"))
                await asyncio.sleep(0.8 * (attempt + 1))
                continue

            if data.get("resultType") not in (None, 1):
                raise RuntimeError(
                    f"ERP 业务失败 resultType={data.get('resultType')} "
                    f"resultMsg={data.get('resultMsg')}"
                )
            return data

        if last_error:
            raise RuntimeError(f"ERP 请求失败: {last_error}") from last_error
        raise RuntimeError("ERP 请求失败")

    async def save_data_item(self, body: dict[str, Any]) -> dict[str, Any]:
        """保存官网内容条目（客户问答等）。"""
        return await self._post(SAVE_API_PATH, body)

    async def list_data_items(self, body: dict[str, Any]) -> dict[str, Any]:
        """分页查询官网内容条目（客户问答列表）。"""
        return await self._post(LIST_API_PATH, body)

    async def trigger_staticize(
        self,
        *,
        url: str | None = None,
        method: str = "GET",
    ) -> dict[str, Any]:
        """触发官网客户问答静态化（public GET/POST，无需 ERP 签名）。"""
        target = (url or self._settings.dj_website_staticize_url).strip()
        if not target:
            raise ValueError("静态化 URL 为空，请配置 DJ_WEBSITE_STATICIZE_URL")

        method_upper = (method or "GET").upper()
        if method_upper not in {"GET", "POST"}:
            raise ValueError("静态化 method 仅支持 GET 或 POST")

        started = time.perf_counter()
        last_error: Exception | None = None
        for attempt in range(2):
            try:
                async with httpx.AsyncClient(
                    timeout=self._settings.dj_website_staticize_timeout_seconds,
                    follow_redirects=True,
                ) as client:
                    if method_upper == "POST":
                        resp = await client.post(target)
                    else:
                        resp = await client.get(target)
                elapsed_ms = int((time.perf_counter() - started) * 1000)
                body_text = (resp.text or "")[:300]
                ok = 200 <= resp.status_code < 300
                return {
                    "ok": ok,
                    "url": target,
                    "method": method_upper,
                    "statusCode": resp.status_code,
                    "elapsedMs": elapsed_ms,
                    "bodyPreview": body_text,
                    "resultMsg": "静态化触发成功" if ok else f"静态化 HTTP {resp.status_code}",
                }
            except Exception as exc:  # noqa: BLE001
                last_error = exc
                await asyncio.sleep(0.8 * (attempt + 1))

        elapsed_ms = int((time.perf_counter() - started) * 1000)
        return {
            "ok": False,
            "url": target,
            "method": method_upper,
            "statusCode": None,
            "elapsedMs": elapsed_ms,
            "bodyPreview": "",
            "resultMsg": f"静态化请求失败: {last_error}",
        }
