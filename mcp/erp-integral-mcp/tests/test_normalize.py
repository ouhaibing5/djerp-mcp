from erp_integral_mcp.normalize import (
    build_jobset_catalog,
    normalize_date_item,
    normalize_jobset_item,
)


def test_normalize_date_item_maps_day_columns():
    item = {
        "personId": "p1",
        "personName": "诸葛亮",
        "personNumber": "P56",
        "orgName": "深圳测试地产",
        "jobstatus": "ONDUTY",
        "score9": 3.0,
        "score10": 7.0,
        "scoreSum": 10.0,
    }
    row = normalize_date_item(
        item,
        start_date="2026-10-01",
        end_date="2026-10-11",
        include_zero_days=False,
    )
    assert row["scoreSum"] == 10.0
    assert row["monthScoreSum"] == 10.0
    assert row["activeDays"] == 2
    assert row["dailyScores"] == [
        {"date": "2026-10-09", "day": 9, "score": 3.0},
        {"date": "2026-10-10", "day": 10, "score": 7.0},
    ]


def test_normalize_date_item_score_sum_is_range_not_month():
    """ERP scoreSum 是全月，区间查询必须重算。"""
    item = {
        "personId": "p2",
        "personName": "任恒恒",
        "personNumber": "62764",
        "score1": 50.0,
        "score2": 56.0,
        "score3": 20.0,
        "score4": 18.0,
        "score5": 66.0,
        "score6": 47.5,
        "score7": 89.0,
        "scoreSum": 461.0,  # 月合计（含 10/6 之后）
    }
    row = normalize_date_item(
        item,
        start_date="2026-10-01",
        end_date="2026-10-05",
        include_zero_days=False,
    )
    assert row["scoreSum"] == 210.0
    assert row["monthScoreSum"] == 461.0


def test_normalize_jobset_item_maps_catalog_and_dedupes_case():
    catalog = build_jobset_catalog(
        [
            {
                "id": "d3d72c28-e522-432c-b9f0-6b2cecacb6f0",
                "name": "新增售盘",
                "category": "BROKER",
                "categoryName": "房源",
                "integralType": "ADDSALEHOUSE",
            },
            {
                "id": "38d552a4-a058-476f-b029-a8d4f3cffaf3",
                "name": "新增租盘",
                "category": "BROKER",
                "categoryName": "房源",
                "integralType": "ADDRENTHOUSE",
            },
            {
                "id": "18465612a12dd8f",
                "name": "获取商机(按专属顾问分配)",
                "category": "OTHER",
                "categoryName": "其他",
                "integralType": "GETBUSINESS",
            },
        ]
    )
    item = {
        "personId": "b5feea16-a470-4a72-bdf8-bf37c7449d94",
        "personName": "诸葛亮",
        "personNumber": "P56",
        "orgName": "深圳测试地产",
        "jobstatus": "ONDUTY",
        "d3d72c28-e522-432c-b9f0-6b2cecacb6f0": 6.0,
        "D3D72C28-E522-432C-B9F0-6B2CECACB6F0": 6.0,
        "38d552a4-a058-476f-b029-a8d4f3cffaf3": 1.0,
        "18465612a12dd8f": 3.0,
        "f61d7534-b050-4565-ae77-499e6ae99ec7": 0.0,
    }
    row = normalize_jobset_item(item, catalog=catalog, include_zero_scores=False)
    assert row["scoreSum"] == 10.0
    assert row["scoredItemCount"] == 3
    names = [x["name"] for x in row["itemScores"]]
    assert names[0] == "新增售盘"
    assert "客日常跟进" not in names
