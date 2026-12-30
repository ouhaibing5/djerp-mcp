"""人名/工号 → personId 解析（复用人员 F7 dataPickerData）。"""

from __future__ import annotations

from typing import Any


def _nested_name(value: Any, *keys: str) -> str | None:
    cur: Any = value
    for key in keys:
        if not isinstance(cur, dict):
            return None
        cur = cur.get(key)
    if cur is None:
        return None
    return str(cur)


def summarize_person(raw: dict[str, Any]) -> dict[str, Any]:
    org_name = (
        _nested_name(raw, "org", "name")
        or raw.get("orgName")
        or raw.get("PPPOSORGNAME")
        or _nested_name(raw, "posorg", "name")
    )
    job_name = _nested_name(raw, "job", "name") or raw.get("jobName")
    return {
        "personId": raw.get("id") or raw.get("personId"),
        "personName": raw.get("name") or raw.get("personName"),
        "personNumber": raw.get("number") or raw.get("personNumber"),
        "orgName": org_name,
        "jobName": job_name,
        "jobStatus": raw.get("jobStatus") or raw.get("jobstatus"),
    }


def pick_best_person(
    candidates: list[dict[str, Any]],
    *,
    person_name: str | None = None,
    person_number: str | None = None,
) -> tuple[dict[str, Any] | None, list[dict[str, Any]]]:
    """从候选中选出唯一命中；多候选时返回 None + 候选列表供消歧。"""
    items = [summarize_person(c) for c in candidates if (c.get("id") or c.get("personId"))]
    if not items:
        return None, []

    if person_number:
        num = person_number.strip().lower()
        exact_num = [
            x for x in items if str(x.get("personNumber") or "").lower() == num
        ]
        if len(exact_num) == 1:
            return exact_num[0], items
        if len(exact_num) > 1:
            return None, exact_num

    if person_name:
        name = person_name.strip()
        exact_name = [
            x for x in items if str(x.get("personName") or "") == name
        ]
        if len(exact_name) == 1:
            return exact_name[0], items
        if len(exact_name) > 1:
            return None, exact_name
        # 唯一模糊命中也可用
        fuzzy = [
            x
            for x in items
            if name.lower() in str(x.get("personName") or "").lower()
        ]
        if len(fuzzy) == 1:
            return fuzzy[0], items
        if len(fuzzy) > 1:
            return None, fuzzy

    if len(items) == 1:
        return items[0], items
    return None, items
