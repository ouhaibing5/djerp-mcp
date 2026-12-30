from erp_integral_mcp.normalize import aggregate_weekly_scores
from erp_integral_mcp.person_resolve import pick_best_person, summarize_person


def test_summarize_person_nested_org():
    raw = {
        "id": "pid-1",
        "name": "诸葛亮",
        "number": "P56",
        "jobStatus": "ONDUTY",
        "org": {"name": "深圳测试地产"},
        "job": {"name": "总经理"},
    }
    item = summarize_person(raw)
    assert item["personId"] == "pid-1"
    assert item["orgName"] == "深圳测试地产"
    assert item["jobName"] == "总经理"


def test_pick_best_person_exact_name():
    candidates = [
        {"id": "a", "name": "张三", "number": "P01"},
        {"id": "b", "name": "张三丰", "number": "P02"},
    ]
    chosen, all_items = pick_best_person(candidates, person_name="张三")
    assert chosen is not None
    assert chosen["personId"] == "a"
    assert len(all_items) == 2


def test_pick_best_person_disambiguation():
    candidates = [
        {"id": "a", "name": "员工一", "number": "P01", "org": {"name": "A店"}},
        {"id": "b", "name": "员工一", "number": "P02", "org": {"name": "B店"}},
    ]
    chosen, all_items = pick_best_person(candidates, person_name="员工一")
    assert chosen is None
    assert len(all_items) == 2


def test_aggregate_weekly_scores():
    daily = [
        {"date": "2026-10-06", "day": 6, "score": 3.0},  # Mon W41
        {"date": "2026-10-09", "day": 9, "score": 7.0},  # Thu W41
    ]
    weeks = aggregate_weekly_scores(
        daily,
        start_date="2026-10-01",
        end_date="2026-10-14",
        include_empty_weeks=True,
    )
    by_week = {w["week"]: w for w in weeks}
    assert "2026-W41" in by_week
    assert by_week["2026-W41"]["scoreSum"] == 10.0
    assert by_week["2026-W41"]["activeDays"] == 2
    # 断层周仍存在
    assert any(w["scoreSum"] == 0 for w in weeks)
