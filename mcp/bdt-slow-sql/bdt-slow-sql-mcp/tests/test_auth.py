from bdt_slow_sql_mcp.config import DEFAULT_BDT_RDS_ID, MODULE_SQL_LIST_API
from bdt_slow_sql_mcp.context import (
    build_module_sql_list_body,
    exclusive_end_day,
    summarize_module_sql,
)
from bdt_slow_sql_mcp.erp.auth import build_auth_headers, build_signature


def test_signature_stable():
    sig = build_signature(
        secret="s",
        third_timestamp="1",
        third_cu_id="cu",
        third_user_id="u",
        third_dc="dc",
        api_path=MODULE_SQL_LIST_API,
    )
    assert len(sig) == 40


def test_person_key_header():
    headers = build_auth_headers(
        secret="s",
        third_cu_id="cu",
        third_user_id="u",
        third_dc="dc",
        api_path=MODULE_SQL_LIST_API,
        timestamp_ms="123",
        auth_mode="personKey",
        content_type="application/x-www-form-urlencoded; charset=UTF-8",
    )
    assert headers["thirdAuthMode"] == "personKey"
    assert headers["djthirdsign"]
    assert "urlencoded" in headers["content-type"]


def test_exclusive_end_day():
    assert exclusive_end_day("2026-11-03") == "2026-11-04"


def test_build_module_sql_list_body():
    body = build_module_sql_list_body(
        query_start_date="2026-11-03",
        query_end_date="2026-11-04",
        rds_id=DEFAULT_BDT_RDS_ID,
        current_page=1,
        page_size=30,
    )
    assert body["rdsid"] == DEFAULT_BDT_RDS_ID
    assert body["queryStartDate"] == "2026-11-03"
    assert body["queryEndDate"] == "2026-11-04"
    assert body["checkTime"] == "flase"
    assert body["pageSize"] == 30


def test_summarize_module_sql():
    row = summarize_module_sql(
        {
            "id": "x1",
            "moduleSqlText": "SELECT 1",
            "maxQueryTimes": 12,
            "maxParseRowCounts": 1000,
            "execCount": 5,
        }
    )
    assert row["id"] == "x1"
    assert row["execCount"] == 5
