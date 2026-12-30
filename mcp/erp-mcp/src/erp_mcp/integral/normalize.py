"""将 ERP 积分统计原始返回规范化为业务可读结构。"""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any


PERSON_META_KEYS_LOWER = frozenset(
    {
        "personid",
        "personname",
        "personnumber",
        "orgname",
        "jobstatus",
        "jobname",
        "id",
        "scoresum",
    }
)


def parse_ymd(value: str) -> date:
    return datetime.strptime(value[:10], "%Y-%m-%d").date()


def _pick(item: dict[str, Any], *keys: str) -> Any:
    for key in keys:
        if key in item and item[key] is not None:
            return item[key]
    return None


def _to_float(value: Any) -> float:
    if value is None or value == "":
        return 0.0
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def summarize_jobset(raw: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": raw.get("id"),
        "name": raw.get("name"),
        "category": raw.get("category"),
        "categoryName": raw.get("categoryName"),
        "integralType": raw.get("integralType"),
    }


def build_jobset_catalog(job_set_list: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    catalog: dict[str, dict[str, Any]] = {}
    for raw in job_set_list:
        item = summarize_jobset(raw)
        job_id = str(item.get("id") or "").strip()
        if not job_id:
            continue
        catalog[job_id.lower()] = item
    return catalog


def person_base(item: dict[str, Any]) -> dict[str, Any]:
    score_sum = _pick(item, "scoreSum", "SCORESUM")
    return {
        "personId": _pick(item, "personId", "PERSONID"),
        "personName": _pick(item, "personName", "PERSONNAME"),
        "personNumber": _pick(item, "personNumber", "PERSONNUMBER"),
        "orgName": _pick(item, "orgName", "ORGNAME"),
        "jobstatus": _pick(item, "jobstatus", "JOBSTATUS"),
        "jobName": _pick(item, "jobName", "JOBNAME"),
        "scoreSum": _to_float(score_sum) if score_sum is not None else None,
    }


def match_person(
    item: dict[str, Any],
    *,
    person_name: str | None = None,
    person_number: str | None = None,
    person_id: str | None = None,
) -> bool:
    base = person_base(item)
    if person_id and str(base.get("personId") or "") != person_id:
        return False
    if person_number:
        pn = str(base.get("personNumber") or "").lower()
        if person_number.lower() not in pn:
            return False
    if person_name:
        name = str(base.get("personName") or "").lower()
        if person_name.lower() not in name:
            return False
    return True


def normalize_date_item(
    item: dict[str, Any],
    *,
    start_date: str,
    end_date: str,
    include_zero_days: bool = False,
) -> dict[str, Any]:
    """INTEGRALDATE：scoreN 对应当月第 N 日积分。"""
    start = parse_ymd(start_date)
    end = parse_ymd(end_date)
    if end < start:
        raise ValueError("end_date 不能早于 start_date")

    daily: list[dict[str, Any]] = []
    cursor = start
    while cursor <= end:
        day = cursor.day
        raw = _pick(item, f"score{day}", f"SCORE{day}")
        score = _to_float(raw)
        if include_zero_days or score != 0:
            daily.append(
                {
                    "date": cursor.isoformat(),
                    "day": day,
                    "score": score,
                }
            )
        cursor += timedelta(days=1)

    base = person_base(item)
    # ERP FSCORESUM 是「月度宽表行」全月合计（score1+…+score31），不是查询区间合计。
    # 区间排名/展示必须用区间内 dailyScores 重算，否则 10/1～10/5 与 10/1～10/10 会得到相同 scoreSum。
    month_score_sum = base.get("scoreSum")
    range_score_sum = round(sum(d["score"] for d in daily), 2)
    base["monthScoreSum"] = (
        round(float(month_score_sum), 2) if month_score_sum is not None else None
    )
    base["scoreSum"] = range_score_sum
    base["dailyScores"] = daily
    base["activeDays"] = len(daily)
    return base


def normalize_jobset_item(
    item: dict[str, Any],
    *,
    catalog: dict[str, dict[str, Any]],
    include_zero_scores: bool = False,
    category: str | None = None,
) -> dict[str, Any]:
    """INTEGRALJOBSET：字段名为积分项 id，需结合 jobSetList 解读。"""
    scores: list[dict[str, Any]] = []
    seen: set[str] = set()

    for key, value in item.items():
        if key.lower() in PERSON_META_KEYS_LOWER:
            continue
        if key.lower().startswith("score") and key.lower() != "scoresum":
            # 按日模式字段，积分项模式忽略
            continue
        job_key = str(key).strip()
        if not job_key or job_key.lower() in seen:
            continue
        # 跳过明显非 UUID/积分项 id 的字段
        if job_key.lower() in {"excesql", "countsql", "statmap"}:
            continue
        seen.add(job_key.lower())
        score = _to_float(value)
        meta = catalog.get(job_key.lower()) or {
            "id": job_key,
            "name": job_key,
            "category": None,
            "categoryName": None,
            "integralType": None,
        }
        if category:
            want = category.strip()
            cat = str(meta.get("category") or "")
            cat_name = str(meta.get("categoryName") or "")
            if want.upper() != cat.upper() and want != cat_name and want.upper() not in cat_name.upper():
                continue
        if not include_zero_scores and score == 0:
            continue
        scores.append(
            {
                "jobSetId": meta.get("id") or job_key,
                "name": meta.get("name"),
                "category": meta.get("category"),
                "categoryName": meta.get("categoryName"),
                "integralType": meta.get("integralType"),
                "score": score,
            }
        )

    scores.sort(key=lambda x: (-float(x["score"]), str(x.get("name") or "")))
    base = person_base(item)
    base["scoreSum"] = round(sum(s["score"] for s in scores), 2)
    base["itemScores"] = scores
    base["scoredItemCount"] = len(scores)
    return base


def group_jobsets_by_category(
    job_sets: list[dict[str, Any]],
) -> dict[str, list[dict[str, Any]]]:
    grouped: dict[str, list[dict[str, Any]]] = {}
    for item in job_sets:
        cat = str(item.get("categoryName") or item.get("category") or "未分类")
        grouped.setdefault(cat, []).append(item)
    return grouped


def aggregate_weekly_scores(
    daily_scores: list[dict[str, Any]],
    *,
    start_date: str,
    end_date: str,
    include_empty_weeks: bool = True,
) -> list[dict[str, Any]]:
    """将 dailyScores 按 ISO 周（周一～周日）聚合。"""
    start = parse_ymd(start_date)
    end = parse_ymd(end_date)
    by_week: dict[str, dict[str, Any]] = {}

    # 先铺满区间内的周，便于看断层
    if include_empty_weeks:
        cursor = start
        while cursor <= end:
            iso = cursor.isocalendar()
            week_key = f"{iso.year}-W{iso.week:02d}"
            week_start = cursor - timedelta(days=cursor.weekday())
            week_end = week_start + timedelta(days=6)
            by_week.setdefault(
                week_key,
                {
                    "week": week_key,
                    "weekStart": week_start.isoformat(),
                    "weekEnd": week_end.isoformat(),
                    "scoreSum": 0.0,
                    "activeDays": 0,
                    "dailyScores": [],
                },
            )
            cursor += timedelta(days=1)

    for day in daily_scores:
        d = parse_ymd(str(day.get("date")))
        iso = d.isocalendar()
        week_key = f"{iso.year}-W{iso.week:02d}"
        week_start = d - timedelta(days=d.weekday())
        week_end = week_start + timedelta(days=6)
        bucket = by_week.setdefault(
            week_key,
            {
                "week": week_key,
                "weekStart": week_start.isoformat(),
                "weekEnd": week_end.isoformat(),
                "scoreSum": 0.0,
                "activeDays": 0,
                "dailyScores": [],
            },
        )
        score = _to_float(day.get("score"))
        bucket["scoreSum"] = round(float(bucket["scoreSum"]) + score, 2)
        if score != 0:
            bucket["activeDays"] = int(bucket["activeDays"]) + 1
        bucket["dailyScores"].append(day)

    weeks = sorted(by_week.values(), key=lambda x: str(x["weekStart"]))
    for w in weeks:
        w["scoreSum"] = round(float(w["scoreSum"]), 2)
    return weeks
