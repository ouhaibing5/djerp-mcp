"""通话记录规范化与转写提取。"""

from __future__ import annotations

import json
from typing import Any

from erp_mcp.call_qc.mask import enum_name, mask_phone, mask_text_phones


def extract_transcript(record_text: Any) -> dict[str, Any]:
    """从 recordText（ASR JSON 字符串或对象）提取句子列表与纯文本。"""
    if record_text is None or record_text == "":
        return {"sentences": [], "fullText": "", "sentenceCount": 0}

    payload: Any = record_text
    if isinstance(record_text, str):
        raw = record_text.strip()
        if not raw:
            return {"sentences": [], "fullText": "", "sentenceCount": 0}
        try:
            payload = json.loads(raw)
        except json.JSONDecodeError:
            masked = mask_text_phones(raw)
            return {
                "sentences": [{"text": masked}],
                "fullText": masked,
                "sentenceCount": 1,
            }

    sentences_raw: list[Any] = []
    if isinstance(payload, dict):
        sentences_raw = list(payload.get("Sentences") or payload.get("sentences") or [])
    elif isinstance(payload, list):
        sentences_raw = payload

    sentences: list[dict[str, str]] = []
    parts: list[str] = []
    for item in sentences_raw:
        if isinstance(item, dict):
            text = str(item.get("Text") or item.get("text") or "").strip()
        else:
            text = str(item).strip()
        if not text:
            continue
        masked = mask_text_phones(text)
        sentences.append({"text": masked})
        parts.append(masked)

    full = "".join(parts) if parts else ""
    return {
        "sentences": sentences,
        "fullText": full,
        "sentenceCount": len(sentences),
    }


def summarize_call_record(
    item: dict[str, Any],
    *,
    include_transcript: bool = False,
    include_record_url: bool = False,
) -> dict[str, Any]:
    """列表/详情统一结构；caller/callee 强制脱敏，不返回明文。"""
    status = item.get("checkRecordStatus")
    dial = item.get("dialSourceType")
    transcript = extract_transcript(item.get("recordText"))

    row: dict[str, Any] = {
        "id": item.get("id"),
        "sessionId": item.get("sessionId"),
        "callDate": item.get("callDate"),
        "startTime": item.get("startTime"),
        "endTime": item.get("endTime"),
        "duration": item.get("duration"),
        "personId": item.get("personId"),
        "personName": (str(item.get("personName") or "").strip() or None),
        "orgId": item.get("orgId"),
        "orgName": item.get("orgName"),
        "cuName": item.get("cuName"),
        "objectId": item.get("objectId"),
        "objectName": item.get("objectName"),
        "keyWord": item.get("keyWord"),
        "callerMasked": mask_phone(item.get("caller")),
        "calleeMasked": mask_phone(item.get("callee") or item.get("calleeFmt")),
        "dialSourceType": enum_name(dial),
        "dialSourceValue": dial.get("value") if isinstance(dial, dict) else None,
        "checkRecordStatus": enum_name(status),
        "checkRecordStatusValue": status.get("value") if isinstance(status, dict) else None,
        "dealRemark": item.get("dealRemark"),
        "hasTranscript": bool(transcript["sentenceCount"]),
        "transcriptPreview": (
            (transcript["fullText"][:160] + ("…" if len(transcript["fullText"]) > 160 else ""))
            if transcript["fullText"]
            else ""
        ),
    }
    if include_transcript:
        row["transcript"] = transcript
    if include_record_url:
        row["recordUrl"] = item.get("recordUrl")
    return row
