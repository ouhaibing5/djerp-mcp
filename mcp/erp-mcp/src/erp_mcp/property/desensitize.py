"""楼栋/房号脱敏（默认开启）。"""

from __future__ import annotations

import copy
import re
from typing import Any

BUILDING_ROOM_FIELDS = ("buildName", "returnRoomNumber", "roomNumber", "roomNumberStr")
# 成交数据强制脱敏字段（入库与查询均不可保留明文房号）
DEAL_ROOM_FIELDS = (
    "buildName",
    "returnRoomNumber",
    "roomNumber",
    "roomNumberStr",
    "buildRoomNumber",
)
MASK_PLACEHOLDER = "***"
FLOOR_ROOM_MASK = "**层 ***"
_PERSON_SENSITIVE_KEYS = frozenset({"phone", "password", "idCard", "id_card"})


def normalize_building_room_display(value: str | None) -> str:
    """解析展示模式：mask（脱敏，默认）或 show（显示）。"""
    if value is None or not str(value).strip():
        return "mask"
    normalized = str(value).strip().lower()
    if normalized in {"show", "display", "显示", "明文", "true", "1"}:
        return "show"
    return "mask"


def resolve_building_room_display(
    *,
    settings_value: str | None,
    override: str | None = None,
) -> str:
    if override is not None and str(override).strip():
        return normalize_building_room_display(override)
    return normalize_building_room_display(settings_value)


def should_show_building_room(*, settings_value: str | None, override: str | None = None) -> bool:
    return resolve_building_room_display(
        settings_value=settings_value,
        override=override,
    ) == "show"


def mask_room_number_str(value: Any) -> str:
    text = str(value or "").strip()
    if not text:
        return text
    if "层" in text:
        return FLOOR_ROOM_MASK
    return MASK_PLACEHOLDER


def mask_scalar(value: Any) -> str:
    text = str(value or "").strip()
    if not text:
        return text
    if re.fullmatch(r"\d+", text):
        return MASK_PLACEHOLDER
    return MASK_PLACEHOLDER


def mask_building_room_fields(item: dict[str, Any]) -> dict[str, Any]:
    """返回副本，对楼栋/房号字段脱敏。"""
    masked = copy.deepcopy(item)
    if "buildName" in masked and masked.get("buildName") not in (None, ""):
        masked["buildName"] = MASK_PLACEHOLDER
    if "returnRoomNumber" in masked and masked.get("returnRoomNumber") not in (None, ""):
        masked["returnRoomNumber"] = MASK_PLACEHOLDER
    if "roomNumber" in masked and masked.get("roomNumber") not in (None, ""):
        masked["roomNumber"] = MASK_PLACEHOLDER
    if "roomNumberStr" in masked and masked.get("roomNumberStr") not in (None, ""):
        masked["roomNumberStr"] = mask_room_number_str(masked.get("roomNumberStr"))
    return masked


def _strip_person_sensitive(node: Any) -> Any:
    if isinstance(node, dict):
        cleaned: dict[str, Any] = {}
        for key, value in node.items():
            if key in _PERSON_SENSITIVE_KEYS:
                continue
            cleaned[key] = _strip_person_sensitive(value)
        return cleaned
    if isinstance(node, list):
        return [_strip_person_sensitive(v) for v in node]
    return node


def mask_deal_room_fields(item: dict[str, Any]) -> dict[str, Any]:
    """成交记录强制脱敏房号类字段，并去掉人员敏感信息。"""
    masked = _strip_person_sensitive(copy.deepcopy(item))
    assert isinstance(masked, dict)
    for field in DEAL_ROOM_FIELDS:
        if field not in masked or masked.get(field) in (None, ""):
            continue
        if field == "roomNumberStr":
            masked[field] = mask_room_number_str(masked.get(field))
        else:
            masked[field] = MASK_PLACEHOLDER
    return masked


def apply_building_room_policy(
    item: dict[str, Any],
    *,
    show_building_room: bool,
) -> dict[str, Any]:
    if show_building_room:
        return copy.deepcopy(item)
    return mask_building_room_fields(item)
