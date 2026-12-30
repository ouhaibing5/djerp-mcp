from __future__ import annotations

from typing import Literal

from mcp.server.mcpserver import MCPServer

from erp_integral_mcp.config import COLUMN_BY_DATE, COLUMN_BY_JOBSET
from erp_integral_mcp.context import get_context
from erp_integral_mcp.normalize import (
    aggregate_weekly_scores,
    build_jobset_catalog,
    group_jobsets_by_category,
    normalize_date_item,
    normalize_jobset_item,
    summarize_jobset,
)
from erp_integral_mcp.person_resolve import pick_best_person, summarize_person
from erp_integral_mcp.transport import run_mcp

mcp = MCPServer("erp_integral")

ColumnType = Literal["INTEGRALDATE", "INTEGRALJOBSET", "date", "jobset"]
GroupBy = Literal["none", "day", "week"]


def _resolve_column_type(column_type: str) -> str:
    raw = (column_type or "").strip().upper()
    if raw in {"INTEGRALDATE", "DATE", "DAY", "DAILY"}:
        return COLUMN_BY_DATE
    if raw in {"INTEGRALJOBSET", "JOBSET", "ITEM", "JOB"}:
        return COLUMN_BY_JOBSET
    raise ValueError(
        "column_type 仅支持 INTEGRALDATE（按日）或 INTEGRALJOBSET（按积分项）"
    )


def _inclusive_end_to_exclusive(end_date: str) -> str:
    """ERP 明细统计 endDay 为开区间（createTime < endDay），把用户含当日的结束日 +1 天。"""
    from datetime import datetime, timedelta

    d = datetime.strptime(end_date[:10], "%Y-%m-%d").date()
    return (d + timedelta(days=1)).isoformat()


def _build_count_body(
    *,
    column_type: str,
    start_date: str,
    end_date: str,
    current_page: int,
    page_size: int,
    person_id: str | None = None,
    job_set_ids: str | None = None,
    exclusive_end: bool = False,
) -> dict:
    start = start_date[:10]
    end = end_date[:10]
    day_end = _inclusive_end_to_exclusive(end) if exclusive_end else end
    body: dict = {
        "columnType": column_type,
        "startDate": start,
        "endDate": day_end if exclusive_end else end,
        "startDay": start,
        "endDay": day_end,
        "currentPage": current_page,
        "pageSize": page_size,
    }
    if person_id:
        body["personId"] = person_id
    if job_set_ids:
        body["jobSetIds"] = job_set_ids
    return body


def _build_person_picker_body(
    *,
    keyword: str,
    current_page: int = 1,
    page_size: int = 20,
    job_status_select: str = "ONDUTY",
) -> dict:
    return {
        "keyWord": keyword,
        "currentPage": current_page,
        "pageSize": page_size,
        "jobStatusSelect": job_status_select,
        "nosys": "YES",
    }


async def _resolve_person_id(
    *,
    person_id: str | None,
    person_name: str | None,
    person_number: str | None,
) -> dict:
    """返回 {personId, resolvedPerson, candidates, needDisambiguation, notFound}。"""
    if person_id and str(person_id).strip():
        return {
            "personId": str(person_id).strip(),
            "resolvedPerson": {"personId": str(person_id).strip()},
            "candidates": [],
            "needDisambiguation": False,
            "notFound": False,
            "resolveSource": "person_id",
        }

    keyword = (person_number or person_name or "").strip()
    if not keyword:
        return {
            "personId": None,
            "resolvedPerson": None,
            "candidates": [],
            "needDisambiguation": False,
            "notFound": False,
            "resolveSource": None,
        }

    ctx = get_context()
    picker = await ctx.client.search_persons(
        _build_person_picker_body(keyword=keyword, page_size=50)
    )
    data = picker.get("data") or {}
    raw_items = list(data.get("items") or [])
    chosen, candidates = pick_best_person(
        raw_items,
        person_name=person_name,
        person_number=person_number,
    )
    if chosen and chosen.get("personId"):
        return {
            "personId": str(chosen["personId"]),
            "resolvedPerson": chosen,
            "candidates": candidates,
            "needDisambiguation": False,
            "notFound": False,
            "resolveSource": "dataPickerData",
        }
    if candidates:
        return {
            "personId": None,
            "resolvedPerson": None,
            "candidates": candidates,
            "needDisambiguation": True,
            "notFound": False,
            "resolveSource": "dataPickerData",
        }
    return {
        "personId": None,
        "resolvedPerson": None,
        "candidates": [],
        "needDisambiguation": False,
        "notFound": True,
        "resolveSource": "dataPickerData",
    }


async def search_persons(
    keyword: str,
    current_page: int = 1,
    page_size: int = 20,
    job_status_select: str = "ONDUTY",
) -> dict:
    """按姓名/工号搜索人员，返回 personId（积分点名查询的前置步骤）。

    对应接口 basedata/person/dataPickerData，与 ERP「积分统计」页员工 F7 同源。
    keyword：姓名、工号或手机号片段。
    job_status_select：ONDUTY（默认，不含离职）/ ALL / DIMISSION。
    命中后把 personId 传给 query_integral_stats，由服务端按人过滤，无需拉全员。
    """
    kw = (keyword or "").strip()
    if not kw:
        raise ValueError("keyword 不能为空")
    ctx = get_context()
    result = await ctx.client.search_persons(
        _build_person_picker_body(
            keyword=kw,
            current_page=current_page,
            page_size=page_size,
            job_status_select=job_status_select or "ONDUTY",
        )
    )
    data = result.get("data") or {}
    items = [summarize_person(x) for x in list(data.get("items") or [])]
    chosen, _ = pick_best_person(items, person_name=kw, person_number=kw)
    return {
        "ok": True,
        "resultType": result.get("resultType"),
        "resultMsg": result.get("resultMsg"),
        "keyword": kw,
        "currentPage": data.get("currentPage", current_page),
        "pageSize": data.get("pageSize", page_size),
        "pageCount": data.get("pageCount"),
        "recordCount": data.get("recordCount"),
        "returnedCount": len(items),
        "suggestedPerson": chosen,
        "items": items,
    }


async def list_integral_jobsets(
    category: str | None = None,
    keyword: str | None = None,
    group_by_category: bool = True,
) -> dict:
    """查询业务动作积分项清单（房源/客户/业绩/考勤等）。

    对应接口 settlement/integralDetail/getIntegralConditon，searchType=integralCount。
    按积分项统计前应先调用本工具，用 id/name/integralType 解读积分字段。
    category：可选，按 category 或 categoryName 过滤（如 BROKER、房源、CUSTOMER、客户）。
    keyword：可选，按名称/类型本地模糊过滤。
    """
    ctx = get_context()
    result = await ctx.client.get_integral_condition(search_type="integralCount")
    data = result.get("data") or {}
    raw_list = list(data.get("jobSetList") or [])
    items = [summarize_jobset(x) for x in raw_list]

    if category:
        cat = category.strip()
        cat_u = cat.upper()
        items = [
            x
            for x in items
            if cat_u == str(x.get("category") or "").upper()
            or cat == str(x.get("categoryName") or "")
            or cat_u in str(x.get("categoryName") or "").upper()
        ]
    if keyword:
        kw = keyword.strip().lower()
        items = [
            x
            for x in items
            if kw in str(x.get("name") or "").lower()
            or kw in str(x.get("integralType") or "").lower()
            or kw in str(x.get("id") or "").lower()
        ]

    payload: dict = {
        "ok": True,
        "resultType": result.get("resultType"),
        "resultMsg": result.get("resultMsg"),
        "count": len(items),
        "items": items,
    }
    if group_by_category:
        payload["byCategory"] = group_jobsets_by_category(items)
    return payload


async def query_integral_stats(
    start_date: str,
    end_date: str,
    column_type: ColumnType = "INTEGRALDATE",
    current_page: int = 1,
    page_size: int = 20,
    person_name: str | None = None,
    person_number: str | None = None,
    person_id: str | None = None,
    only_scored: bool = True,
    include_zero_scores: bool = False,
    category: str | None = None,
    enrich_jobsets: bool = True,
    group_by: GroupBy = "none",
    auto_resolve_person: bool = True,
    rank_by_range: bool | None = None,
) -> dict:
    """统计人员业务动作积分。

    对应接口 settlement/integralDetail/integralCountData（支持 body.personId 服务端过滤）。
    column_type:
      - INTEGRALDATE / date：按日历日，返回 dailyScores
      - INTEGRALJOBSET / jobset：按积分项，返回 itemScores
    重要：INTEGRALDATE 下 ERP 的 scoreSum 是「月度行」全月合计，不是区间合计。
    本工具会把 scoreSum 重算为区间日分之和，并用 monthScoreSum 保留 ERP 原值。
    rank_by_range：按日排行时默认 true（未点名），会翻页拉全员后按区间分重排，避免 TopN 被月合计误导。
    点名查询：优先传 person_id；或 person_name 自动 F7 解析。
    group_by=week：在按日结果上聚合 weeklyScores。
    """
    resolved = _resolve_column_type(str(column_type))
    ctx = get_context()

    resolve_info: dict = {
        "personId": person_id,
        "resolvedPerson": None,
        "candidates": [],
        "needDisambiguation": False,
        "notFound": False,
        "resolveSource": None,
    }
    effective_person_id = (person_id or "").strip() or None

    if auto_resolve_person and not effective_person_id and (person_name or person_number):
        resolve_info = await _resolve_person_id(
            person_id=None,
            person_name=person_name,
            person_number=person_number,
        )
        if resolve_info["needDisambiguation"]:
            return {
                "ok": False,
                "needDisambiguation": True,
                "resultMsg": "匹配到多人，请用 candidates[].personId 指定后再查",
                "keyword": person_number or person_name,
                "candidates": resolve_info["candidates"],
            }
        if resolve_info["notFound"]:
            return {
                "ok": False,
                "notFound": True,
                "resultMsg": "未找到匹配人员，请换姓名/工号或先 search_persons",
                "keyword": person_number or person_name,
                "candidates": [],
            }
        effective_person_id = resolve_info["personId"]

    # 点名时默认放宽 only_scored，避免个人零分周被整页滤掉
    effective_only_scored = only_scored
    if effective_person_id and only_scored and (person_name or person_number or person_id):
        effective_only_scored = False

    do_range_rank = rank_by_range
    if do_range_rank is None:
        do_range_rank = (
            resolved == COLUMN_BY_DATE and not effective_person_id
        )

    catalog: dict = {}
    jobsets_summary: list | None = None
    job_set_ids: str | None = None
    # INTEGRALJOBSET 必须传 jobSetIds，否则接口不生成各积分项分值列
    if resolved == COLUMN_BY_JOBSET:
        cond = await ctx.client.get_integral_condition(search_type="integralCount")
        job_list = list((cond.get("data") or {}).get("jobSetList") or [])
        if not job_list:
            return {
                "ok": False,
                "resultMsg": "当前公司未配置积分项（jobSetList 为空），无法按积分项统计",
            }
        catalog = build_jobset_catalog(job_list)
        jobsets_summary = [summarize_jobset(x) for x in job_list]
        job_set_ids = ",".join(
            str(x.get("id")) for x in job_list if x.get("id")
        )

    gb = (group_by or "none").lower()
    fetch_page_size = 100 if do_range_rank else (
        page_size if not effective_person_id else max(page_size, 1)
    )
    pages_to_fetch = [current_page]
    if do_range_rank:
        # 先探一页拿 pageCount，再拉全量
        probe_body = _build_count_body(
            column_type=resolved,
            start_date=start_date,
            end_date=end_date,
            current_page=1,
            page_size=fetch_page_size,
            person_id=effective_person_id,
            job_set_ids=job_set_ids,
            exclusive_end=(resolved == COLUMN_BY_JOBSET),
        )
        probe = await ctx.client.integral_count_data(probe_body)
        probe_data = probe.get("data") or {}
        page_count = int(probe_data.get("pageCount") or 1)
        pages_to_fetch = list(range(1, page_count + 1))
        raw_items = list(probe_data.get("items") or [])
        result = probe
        data = probe_data
        for page in pages_to_fetch[1:]:
            body = _build_count_body(
                column_type=resolved,
                start_date=start_date,
                end_date=end_date,
                current_page=page,
                page_size=fetch_page_size,
                person_id=effective_person_id,
                job_set_ids=job_set_ids,
                exclusive_end=(resolved == COLUMN_BY_JOBSET),
            )
            page_result = await ctx.client.integral_count_data(body)
            raw_items.extend(list((page_result.get("data") or {}).get("items") or []))
        body = probe_body
    else:
        body = _build_count_body(
            column_type=resolved,
            start_date=start_date,
            end_date=end_date,
            current_page=current_page,
            page_size=fetch_page_size,
            person_id=effective_person_id,
            job_set_ids=job_set_ids,
            exclusive_end=(resolved == COLUMN_BY_JOBSET),
        )
        result = await ctx.client.integral_count_data(body)
        data = result.get("data") or {}
        raw_items = list(data.get("items") or [])

    people: list[dict] = []
    if resolved == COLUMN_BY_DATE:
        for item in raw_items:
            row = normalize_date_item(
                item,
                start_date=start_date,
                end_date=end_date,
                include_zero_days=include_zero_scores,
            )
            if effective_only_scored and not row.get("scoreSum"):
                continue
            if gb == "week":
                row["weeklyScores"] = aggregate_weekly_scores(
                    row.get("dailyScores") or [],
                    start_date=start_date,
                    end_date=end_date,
                    include_empty_weeks=True,
                )
            people.append(row)
        people.sort(
            key=lambda x: (-float(x.get("scoreSum") or 0), str(x.get("personName") or ""))
        )
    else:
        for item in raw_items:
            row = normalize_jobset_item(
                item,
                catalog=catalog,
                include_zero_scores=include_zero_scores,
                category=category,
            )
            if effective_only_scored and not row.get("scoreSum"):
                continue
            people.append(row)
        people.sort(
            key=lambda x: (-float(x.get("scoreSum") or 0), str(x.get("personName") or ""))
        )

    ranked_total = len(people)
    if do_range_rank:
        start_idx = max(0, (current_page - 1) * page_size)
        end_idx = start_idx + page_size
        page_people = people[start_idx:end_idx]
        out_page_count = max(1, (ranked_total + page_size - 1) // page_size) if ranked_total else 1
    else:
        page_people = people
        out_page_count = data.get("pageCount")
        ranked_total = data.get("recordCount")

    response: dict = {
        "ok": True,
        "resultType": result.get("resultType"),
        "resultMsg": result.get("resultMsg"),
        "columnType": resolved,
        "startDate": start_date[:10],
        "endDate": end_date[:10],
        "queryEndDay": body.get("endDay"),
        "scoreBasis": "rangeSum" if resolved == COLUMN_BY_DATE else "jobsetSum",
        "rankByRange": bool(do_range_rank),
        "currentPage": current_page if do_range_rank else data.get("currentPage", body["currentPage"]),
        "pageSize": page_size if do_range_rank else data.get("pageSize", body["pageSize"]),
        "pageCount": out_page_count,
        "recordCount": ranked_total,
        "returnedCount": len(page_people),
        "serverPersonId": effective_person_id,
        "resolvedPerson": resolve_info.get("resolvedPerson"),
        "filters": {
            "personName": person_name,
            "personNumber": person_number,
            "personId": effective_person_id,
            "onlyScored": effective_only_scored,
            "includeZeroScores": include_zero_scores,
            "category": category,
            "groupBy": gb,
            "rankByRange": bool(do_range_rank),
        },
        "people": page_people,
        "note": (
            "scoreSum=查询区间日分合计；monthScoreSum=ERP 月度行原值（勿直接当区间排名）"
            if resolved == COLUMN_BY_DATE
            else None
        ),
    }
    if jobsets_summary is not None:
        response["jobSetCount"] = len(jobsets_summary)
    return response


def register_tools(target: MCPServer) -> None:
    target.tool()(search_persons)
    target.tool()(list_integral_jobsets)
    target.tool()(query_integral_stats)


register_tools(mcp)


def run() -> None:
    run_mcp(mcp, default_port=8766)
