"""号码与敏感片段脱敏。"""

from __future__ import annotations

import re
from typing import Any

# 大陆手机号 / 固话常见形态
_PHONE_RE = re.compile(
    r"(?<!\d)(1[3-9]\d{9}|\d{3,4}-?\d{7,8}|\d{11,12})(?!\d)"
)
# 口语拆开的号码片段：131，731，首付323 → 连读数字串
_SPOKEN_DIGIT_RUN = re.compile(r"(?:\d[\d\s，,、.-]{6,}\d)")


def mask_phone(value: Any) -> str | None:
    """13812345678 → 138****5678；短号码保留末 4 位前加 ****。"""
    if value is None:
        return None
    s = str(value).strip()
    if not s:
        return None
    digits = re.sub(r"\D", "", s)
    if len(digits) >= 7:
        return f"{digits[:3]}****{digits[-4:]}"
    if len(digits) >= 4:
        return f"****{digits[-4:]}"
    return "****"


def mask_text_phones(text: str | None) -> str:
    """正文中出现的号码一并脱敏。"""
    if not text:
        return ""

    def _repl(m: re.Match[str]) -> str:
        return mask_phone(m.group(0)) or "****"

    out = _PHONE_RE.sub(_repl, text)

    def _spoken(m: re.Match[str]) -> str:
        raw = m.group(0)
        digits = re.sub(r"\D", "", raw)
        if len(digits) >= 7:
            return mask_phone(digits) or "****"
        return raw

    return _SPOKEN_DIGIT_RUN.sub(_spoken, out)


def enum_name(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, dict):
        return value.get("name") or value.get("value")
    return str(value)
