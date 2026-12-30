from erp_mcp.config import get_settings
from erp_mcp.erp.auth import build_auth_headers, build_signature
from erp_mcp.transport import reset_request_headers, set_request_headers


def test_signature_deterministic_and_sorted():
    sig1 = build_signature(
        secret="sec",
        third_timestamp="100",
        third_cu_id="cu",
        third_user_id="u",
        third_dc="dc",
        api_path="settlement/integralDetail/integralCountData",
    )
    sig2 = build_signature(
        secret="sec",
        third_timestamp="100",
        third_cu_id="cu",
        third_user_id="u",
        third_dc="dc",
        api_path="settlement/integralDetail/integralCountData",
    )
    assert sig1 == sig2
    assert len(sig1) == 40


def test_auth_headers_include_client_id_when_set():
    headers = build_auth_headers(
        secret="sec",
        third_cu_id="cu",
        third_user_id="u",
        third_dc="dc",
        api_path="broker/roomListing/listStatus",
        timestamp_ms="100",
        client_id="PERSONKEY",
    )
    assert headers["thirdClientId"] == "PERSONKEY"


def test_auth_headers_omit_client_id_when_empty():
    headers = build_auth_headers(
        secret="sec",
        third_cu_id="cu",
        third_user_id="u",
        third_dc="dc",
        api_path="broker/roomListing/listStatus",
        timestamp_ms="100",
    )
    assert "thirdClientId" not in headers


def test_request_header_client_id_maps_to_settings():
    token = set_request_headers(
        {
            "x-erp-base-url": "https://s.dingjianyun.com/dingjian/",
            "x-erp-secret": "sec",
            "x-erp-cu-id": "cu",
            "x-erp-user-id": "u",
            "x-erp-dc": "dc",
            "x-erp-client-id": "PERSONKEY",
        }
    )
    try:
        settings = get_settings()
        assert settings.erp_client_id == "PERSONKEY"
    finally:
        reset_request_headers(token)
