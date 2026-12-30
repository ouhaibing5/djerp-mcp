from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any, Literal

from mcp.server.mcpserver import MCPServer

from erp_call_qc_mcp.context import get_context
from erp_call_qc_mcp.normalize import summarize_call_record
from erp_call_qc_mcp.qc_rules import annotate_record_qc
from erp_call_qc_mcp.transport import run_mcp

mcp = MCPServer("erp_call_qc")

RiskFilter = Literal["all", "high", "medium", "any"]


def _inclusive_end_to_exclusive(end_date: str) -> str:
    """ERP 列表 endDate 为开区间（callDate < endDate），把用户含当日的结束日 +1 天。"""
    d = datetime.strptime(end_date[:10], "%Y-%m-%d").date()
    return (d + timedelta(days=1)).isoformat()


def _build_list_body(
    *,
    start_date: str,
    end_date: str,
    current_page: int,
    page_size: int,
    key_word: str = "",
    check_record_status: str = "",
) -> dict[str, Any]:
    return {
        "keyWord": key_word or "",
        "startDate": start_date[:10],
        "endDate": _inclusive_end_to_exclusive(end_date),
        "currentPage": current_page,
        "pageSize": page_size,
        "checkRecordStatus": check_record_status or "",
    }


def _match_person(row: dict[str, Any], person_name: str | None) -> bool:
    if not person_name:
        return True
    target = person_name.strip()
    if not target:
        return True
    name = str(row.get("personName") or "")
    return target in name


def _match_dial(row: dict[str, Any], dial_source: str | None) -> bool:
    if not dial_source:
        return True
    target = dial_source.strip().upper()
    if not target:
        return True
    val = str(row.get("dialSourceValue") or "").upper()
    name = str(row.get("dialSourceType") or "")
    return target == val or target in name.upper() or target in val


def _normalize_items(
    raw_items: list[dict[str, Any]],
    *,
    include_transcript: bool,
    include_record_url: bool,
    with_qc: bool,
    person_name: str | None,
    dial_source: str | None,
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for item in raw_items:
        if not isinstance(item, dict):
            continue
        row = summarize_call_record(
            item,
            include_transcript=include_transcript,
            include_record_url=include_record_url,
        )
        if not _match_person(row, person_name):
            continue
        if not _match_dial(row, dial_source):
            continue
        if with_qc:
            # QC 需要全文；列表默认只有 preview，临时补 transcript
            if not include_transcript:
                full = summarize_call_record(
                    item, include_transcript=True, include_record_url=False
                )
                row["transcript"] = full.get("transcript")
            row = annotate_record_qc(row)
            if not include_transcript:
                row.pop("transcript", None)
        rows.append(row)
    return rows


async def search_call_records(
    start_date: str,
    end_date: str,
    key_word: str = "",
    current_page: int = 1,
    page_size: int = 20,
    check_record_status: str = "",
    person_name: str | None = None,
    dial_source: str | None = None,
    include_transcript: bool = False,
    include_record_url: bool = False,
    with_qc_hint: bool = False,
) -> dict:
    """查询鼎尖通话质检录音列表（号码已脱敏）。

    对应 basedata/phoneManager/getCheckRecordListData。
    start_date / end_date：YYYY-MM-DD（含端点；工具会把 endDate 转为 ERP 开区间 +1 天）。
    key_word：ERP 关键词（姓名、业务关键词「电话」「微信」等）。
    check_record_status：如 HANDLEING（待处理）；空=全部。
    person_name / dial_source：本地二次过滤（售盘 LISTING_SALE、租盘 LISTING_RENT 等）。
    include_transcript：是否返回完整转写（默认仅 preview；SABCD/精读设 true，列表已含全文无需另调详情）。
    with_qc_hint：附加规则预检 violationHits（非最终裁定）。
    返回字段 callerMasked / calleeMasked，绝不含明文号码。
    """
    if page_size > 100:
        page_size = 100
    if page_size < 1:
        page_size = 20
    ctx = get_context()
    body = _build_list_body(
        start_date=start_date,
        end_date=end_date,
        current_page=current_page,
        page_size=page_size,
        key_word=key_word,
        check_record_status=check_record_status,
    )
    result = await ctx.client.get_check_record_list(body)
    data = result.get("data") or {}
    raw_items = list(data.get("items") or [])
    items = _normalize_items(
        raw_items,
        include_transcript=include_transcript,
        include_record_url=include_record_url,
        with_qc=with_qc_hint,
        person_name=person_name,
        dial_source=dial_source,
    )
    return {
        "ok": True,
        "resultType": result.get("resultType"),
        "resultMsg": result.get("resultMsg"),
        "startDate": start_date[:10],
        "endDate": end_date[:10],
        "currentPage": data.get("currentPage", current_page),
        "pageSize": data.get("pageSize", page_size),
        "pageCount": data.get("pageCount"),
        "recordCount": data.get("recordCount"),
        "returnedCount": len(items),
        "phonesMasked": True,
        "filters": {
            "keyWord": key_word,
            "checkRecordStatus": check_record_status,
            "personName": person_name,
            "dialSource": dial_source,
            "withQcHint": with_qc_hint,
        },
        "items": items,
        "note": "号码已脱敏；违规命中仅为规则预检，SABCD 评级由 Skill 结合 SOP 给出。",
    }


async def scan_call_violations(
    start_date: str,
    end_date: str,
    key_word: str = "",
    person_name: str | None = None,
    dial_source: str | None = None,
    risk_filter: RiskFilter = "any",
    max_pages: int = 5,
    page_size: int = 50,
    include_record_url: bool = False,
) -> dict:
    """批量扫描通话转写，做违规规则预检（询问电话/微信/钥匙密码等）。

    用于管理层质检抽检：返回 riskLevel 非 none 的记录摘要 + violationHits。
    risk_filter：all=全部带标注；any=仅有命中；high/medium=按严重度。
    max_pages 默认 5、page_size 默认 50，避免一次拉全库。
    最终 SABCD 与是否立案由 Skill/人工裁定，本工具不替代。
    """
    if page_size > 100:
        page_size = 100
    if max_pages < 1:
        max_pages = 1
    if max_pages > 20:
        max_pages = 20

    ctx = get_context()
    rf = (risk_filter or "any").lower()
    flagged: list[dict[str, Any]] = []
    total_scanned = 0
    page_count_seen = 1

    for page in range(1, max_pages + 1):
        body = _build_list_body(
            start_date=start_date,
            end_date=end_date,
            current_page=page,
            page_size=page_size,
            key_word=key_word,
        )
        result = await ctx.client.get_check_record_list(body)
        data = result.get("data") or {}
        page_count_seen = int(data.get("pageCount") or 1)
        raw_items = list(data.get("items") or [])
        if not raw_items:
            break
        rows = _normalize_items(
            raw_items,
            include_transcript=True,
            include_record_url=include_record_url,
            with_qc=True,
            person_name=person_name,
            dial_source=dial_source,
        )
        total_scanned += len(rows)
        for row in rows:
            risk = str(row.get("riskLevel") or "none")
            if rf == "all":
                flagged.append(row)
            elif rf == "any" and risk != "none":
                flagged.append(row)
            elif rf == "high" and risk == "high":
                flagged.append(row)
            elif rf == "medium" and risk in ("medium", "high"):
                flagged.append(row)

        if page >= page_count_seen:
            break

    # 输出精简字段，避免全文淹没上下文
    summaries: list[dict[str, Any]] = []
    for row in flagged:
        summaries.append(
            {
                "id": row.get("id"),
                "callDate": row.get("callDate"),
                "personName": row.get("personName"),
                "orgName": row.get("orgName"),
                "duration": row.get("duration"),
                "dialSourceType": row.get("dialSourceType"),
                "keyWord": row.get("keyWord"),
                "callerMasked": row.get("callerMasked"),
                "calleeMasked": row.get("calleeMasked"),
                "riskLevel": row.get("riskLevel"),
                "violationCount": row.get("violationCount"),
                "violationHits": row.get("violationHits"),
                "transcriptPreview": row.get("transcriptPreview"),
                "recordUrl": row.get("recordUrl") if include_record_url else None,
            }
        )

    by_code: dict[str, int] = {}
    for row in flagged:
        for hit in row.get("violationHits") or []:
            code = str(hit.get("code") or "UNKNOWN")
            by_code[code] = by_code.get(code, 0) + 1

    return {
        "ok": True,
        "startDate": start_date[:10],
        "endDate": end_date[:10],
        "phonesMasked": True,
        "scannedCount": total_scanned,
        "flaggedCount": len(summaries),
        "pagesFetched": min(max_pages, page_count_seen),
        "pageCountTotal": page_count_seen,
        "riskFilter": rf,
        "violationCodeCounts": by_code,
        "items": summaries,
        "note": (
            "规则预检仅供抽检线索；询问客户/房东电话、口述号码、引导私加微信等 "
            "需结合上下文人工确认。完整 SABCD 评级见 Skill。"
        ),
    }


def register_tools(target: MCPServer) -> None:
    target.tool()(search_call_records)
    target.tool()(scan_call_violations)


register_tools(mcp)


def run() -> None:
    run_mcp(mcp, default_port=8765)
