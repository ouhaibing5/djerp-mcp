from __future__ import annotations

import asyncio
import logging
from typing import Any
from urllib.parse import urljoin

import httpx

from erp_mcp.config import (
    CHECK_RECORD_LIST_API,
    COUNT_DATA_API,
    GET_CONDITION_API,
    PERSON_PICKER_API,
    Settings,
)
from erp_mcp.erp.auth import build_auth_headers

logger = logging.getLogger(__name__)


class ErpClient:
    """调用鼎尖 ERP 第三方开放接口（签名鉴权，无需 Bearer Token）。"""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        settings.validate_credentials()

    def _url(self, api_path: str) -> str:
        return urljoin(self._settings.base_url, f"{api_path}?djrqformat=pcjson")

    async def _post(self, api_path: str, body: dict[str, Any]) -> dict[str, Any]:
        last_error: Exception | None = None
        for attempt in range(3):
            headers = build_auth_headers(
                secret=self._settings.erp_secret,
                third_cu_id=self._settings.erp_cu_id,
                third_user_id=self._settings.erp_user_id,
                third_dc=self._settings.erp_dc,
                api_path=api_path,
                client_id=self._settings.erp_client_id,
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

    async def get_check_record_list(self, body: dict[str, Any]) -> dict[str, Any]:
        return await self._post(CHECK_RECORD_LIST_API, body)

    async def get_integral_condition(
        self, *, search_type: str = "integralCount"
    ) -> dict[str, Any]:
        return await self._post(
            GET_CONDITION_API,
            {"searchType": search_type},
        )

    async def integral_count_data(self, body: dict[str, Any]) -> dict[str, Any]:
        return await self._post(COUNT_DATA_API, body)

    async def search_persons(self, body: dict[str, Any]) -> dict[str, Any]:
        """人员 F7：basedata/person/dataPickerData（与积分页员工选择器同源）。"""
        return await self._post(PERSON_PICKER_API, body)

    async def list_status(self, body: dict[str, Any]) -> dict[str, Any]:
        return await self._post("broker/roomListing/listStatus", body)

    async def list_index_data(self, body: dict[str, Any]) -> dict[str, Any]:
        return await self._post("broker/roomListing/listIndexData", body)

    async def get_room_img(self, body: dict[str, Any]) -> dict[str, Any]:
        """按房源 ID 查询实勘/户型等图片（getRoomImg）。"""
        return await self._post("broker/listingImage/getRoomImg", body)

    async def get_deal_list(self, body: dict[str, Any]) -> dict[str, Any]:
        """查询历史成交列表（getDealList，近 N 年由调用方传日期）。"""
        return await self._post("broker/roomListingHistory/getDealList", body)

    async def get_deal_bill_data(self, body: dict[str, Any]) -> dict[str, Any]:
        """查询成交报告列表（trade/dealReport/getDealBillData）。"""
        return await self._post("trade/dealReport/getDealBillData", body)
