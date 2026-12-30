"""通话违规规则预检（关键词/正则，供 Skill 人工复核）。"""

from __future__ import annotations

import re
from typing import Any

# 规则：询问/交换客户、房东敏感联系方式，绕开系统私联
VIOLATION_RULES: list[dict[str, Any]] = [
    {
        "code": "ASK_PHONE",
        "severity": "high",
        "title": "询问或交换电话号码",
        "patterns": [
            r"电话号码",
            r"手机号码?",
            r"(留|留个|报|报一下|说一下|记|抄|写).{0,6}(一下)?(电话|手机|号码)",
            r"(你的|对方的|他的|她的)(电话|手机|号码)",
            r"换(个)?(电话|手机号)",
            r"打给我(这个)?号",
            r"房东.{0,6}(电话|手机|号)",
            r"客户.{0,6}(电话|手机|号)",
            r"私人(电话|手机)",
            r"(把|将).{0,4}(电话|手机号).{0,4}(给我|记下来|发我)",
        ],
    },
    {
        "code": "ASK_WECHAT",
        "severity": "medium",
        "title": "引导加微信/私下沟通",
        "patterns": [
            r"加我微信",
            r"加一下微信",
            r"你的微信",
            r"加微信",
            r"微信.{0,6}(聊|说|联系)",
            r"私下(联系|聊)",
            r"私联",
        ],
    },
    {
        "code": "SPEAK_PHONE_DIGITS",
        "severity": "high",
        "title": "口述号码数字串",
        "patterns": [
            # 连续 7+ 位数字（含空格/顿号拆开）
            r"(?:1[3-9][\d\s，,、]{8,}\d)",
            r"(?:\d[\s，,、.-]?){7,}\d",
        ],
    },
    {
        "code": "BYPASS_SYSTEM",
        "severity": "medium",
        "title": "绕开系统联系（让对方回拨/另约私下）",
        "patterns": [
            r"你(给我)?打(过来|回来|过去)",
            r"你挂(了)?(电话)?.{0,8}(再|又).{0,6}(打|加)",
            r"别走系统",
            r"系统上打的有录音",
            r"不走公司",
        ],
    },
    {
        "code": "ASK_KEY_PASSWORD",
        "severity": "medium",
        "title": "索要钥匙位置/门禁密码等敏感信息",
        "patterns": [
            r"钥匙.{0,4}(在哪|位置|放哪)",
            r"(门禁|门锁|密码锁?).{0,6}(密码|号)",
            r"(密码|口令).{0,8}(告诉|发|给)",
        ],
    },
]


def _compile_rules() -> list[dict[str, Any]]:
    compiled: list[dict[str, Any]] = []
    for rule in VIOLATION_RULES:
        compiled.append(
            {
                **rule,
                "_res": [re.compile(p, re.IGNORECASE) for p in rule["patterns"]],
            }
        )
    return compiled


_COMPILED = _compile_rules()

_SEVERITY_RANK = {"high": 3, "medium": 2, "low": 1}


def scan_transcript_violations(full_text: str) -> list[dict[str, Any]]:
    """对转写全文做规则命中；返回去重后的违规列表。"""
    if not full_text or not full_text.strip():
        return []

    hits: list[dict[str, Any]] = []
    seen: set[str] = set()
    for rule in _COMPILED:
        for rx in rule["_res"]:
            m = rx.search(full_text)
            if not m:
                continue
            key = rule["code"]
            if key in seen:
                break
            seen.add(key)
            snippet = full_text[max(0, m.start() - 20) : m.end() + 20]
            hits.append(
                {
                    "code": rule["code"],
                    "severity": rule["severity"],
                    "title": rule["title"],
                    "matched": m.group(0)[:80],
                    "snippet": snippet[:160],
                }
            )
            break
    hits.sort(key=lambda x: -_SEVERITY_RANK.get(str(x.get("severity")), 0))
    return hits


def annotate_record_qc(row: dict[str, Any]) -> dict[str, Any]:
    """在已规范化记录上附加 violationHits / riskLevel。"""
    text = ""
    transcript = row.get("transcript") or {}
    if isinstance(transcript, dict):
        text = str(transcript.get("fullText") or "")
    if not text:
        text = str(row.get("transcriptPreview") or "")

    hits = scan_transcript_violations(text)
    risk = "none"
    if any(h.get("severity") == "high" for h in hits):
        risk = "high"
    elif hits:
        risk = "medium"

    out = dict(row)
    out["violationHits"] = hits
    out["violationCount"] = len(hits)
    out["riskLevel"] = risk
    return out
