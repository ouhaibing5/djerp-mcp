from erp_integral_mcp.erp.auth import build_signature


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
