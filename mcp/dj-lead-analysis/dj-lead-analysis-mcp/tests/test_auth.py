from dj_lead_analysis_mcp.config import LIST_FOLLOWS_API, LIST_LEADS_API
from dj_lead_analysis_mcp.erp.auth import build_auth_headers, build_signature
from dj_lead_analysis_mcp.context import (
    build_list_follows_body,
    build_list_leads_body,
    exclusive_end_day,
    summarize_lead,
)


def test_signature_stable():
    sig = build_signature(
        secret="s",
        third_timestamp="1",
        third_cu_id="cu",
        third_user_id="u",
        third_dc="dc",
        api_path="projectm/projectCustomer/listData",
    )
    assert len(sig) == 40


def test_person_key_header():
    headers = build_auth_headers(
        secret="s",
        third_cu_id="cu",
        third_user_id="u",
        third_dc="dc",
        api_path=LIST_LEADS_API,
        timestamp_ms="123",
        auth_mode="personKey",
    )
    assert headers["thirdAuthMode"] == "personKey"
    assert headers["djthirdsign"]


def test_exclusive_end_day():
    assert exclusive_end_day("2026-10-31") == "2026-11-01"


def test_build_bodies():
    lead_body = build_list_leads_body(
        start_day="2026-10-01",
        end_day="2026-10-31",
        current_page=1,
        page_size=50,
    )
    assert lead_body["startDay"] == "2026-10-01"
    assert lead_body["endDay"] == "2026-11-01"
    assert LIST_LEADS_API.endswith("listData")
    assert LIST_FOLLOWS_API.endswith("listData")

    follow_body = build_list_follows_body(customer_id="abc", page_size=20)
    assert follow_body["customerId"] == "abc"
    assert follow_body["pageSize"] == 20


def test_summarize_lead():
    row = summarize_lead(
        {
            "id": "1",
            "name": "测",
            "customerStatus": {"name": "已成交", "value": "DEALED"},
            "customerStatusStr": "已成交",
            "fromType": {"name": "官网", "value": "WEB"},
            "followPerson": {"id": "p1", "name": "张三"},
        }
    )
    assert row["converted"] is True
    assert row["followPersonName"] == "张三"
