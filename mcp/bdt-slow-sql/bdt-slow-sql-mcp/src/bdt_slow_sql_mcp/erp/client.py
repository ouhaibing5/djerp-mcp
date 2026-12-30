from __future__ import annotations

import asyncio
import logging
from typing import Any
from urllib.parse import urljoin

import httpx

from bdt_slow_sql_mcp.config import Settings
from bdt_slow_sql_mcp.erp.auth import build_auth_headers

logger = logging.getLogger(__name__)


class ErpClient:
    """调用鼎尖第三方开放接口（签名鉴权，无需 Cookie）。"""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        settings.validate_credentials()

    def _url(self, api_path: str) -> str:
        return urljoin(self._settings.base_url, f"{api_path}?djrqformat=pcjson")

    def _content_type(self) -> str:
        fmt = (self._settings.erp_body_format or "form").strip().lower()
        if fmt == "json":
            return "application/json;charset=UTF-8"
        return "application/x-www-form-urlencoded; charset=UTF-8"

    async def _post(self, api_path: str, body: dict[str, Any]) -> dict[str, Any]:
        last_error: Exception | None = None
        use_json = (self._settings.erp_body_format or "form").strip().lower() == "json"
        for attempt in range(3):
            headers = build_auth_headers(
                secret=self._settings.erp_secret,
                third_cu_id=self._settings.erp_cu_id,
                third_user_id=self._settings.erp_user_id,
                third_dc=self._settings.erp_dc,
                api_path=api_path,
                auth_mode=self._settings.erp_auth_mode,
                content_type=self._content_type(),
            )
            form_body = {k: "" if v is None else str(v) for k, v in body.items()}
            try:
                async with httpx.AsyncClient(
                    timeout=self._settings.erp_timeout_seconds
                ) as client:
                    if use_json:
                        resp = await client.post(
                            self._url(api_path),
                            headers=headers,
                            json=body,
                        )
                    else:
                        resp = await client.post(
                            self._url(api_path),
                            headers=headers,
                            data=form_body,
                        )
                if resp.status_code >= 400:
                    raise RuntimeError(
                        f"ERP HTTP {resp.status_code} {api_path}: {resp.text[:300]}"
                    )
                ctype = (resp.headers.get("content-type") or "").lower()
                text = resp.text or ""
                if "text/html" in ctype or text.lstrip().startswith("<!"):
                    raise RuntimeError(
                        f"ERP 返回登录页/HTML，而非 JSON（{api_path}）。"
                        "请确认第三方签名有效且 SubMenu 已注册并同步。"
                    )
                data = resp.json()
            except Exception as exc:  # noqa: BLE001
                last_error = exc
                await asyncio.sleep(0.6 * (attempt + 1))
                continue

            if not isinstance(data, dict):
                raise RuntimeError(f"ERP 返回非 JSON 对象: {type(data)}")

            if data.get("resultType") in (903, "903"):
                last_error = RuntimeError(str(data.get("resultMsg") or "QPS限流"))
                await asyncio.sleep(0.8 * (attempt + 1))
                continue

            # Controller 分页常直接返回 items/currentPage，无 resultType
            if data.get("resultType") not in (None, 1) and "items" not in data:
                raise RuntimeError(
                    f"ERP 业务失败 resultType={data.get('resultType')} "
                    f"resultMsg={data.get('resultMsg')}"
                )
            return data

        if last_error:
            raise RuntimeError(f"ERP 请求失败: {last_error}") from last_error
        raise RuntimeError("ERP 请求失败")

    async def module_sql_list(self, body: dict[str, Any]) -> dict[str, Any]:
        return await self._post(self._settings.module_sql_list_api, body)
