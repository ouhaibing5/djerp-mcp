from erp_call_qc_mcp.mask import mask_phone, mask_text_phones


def test_mask_mobile():
    assert mask_phone("13953756726") == "139****6726"
    assert mask_phone("15668199961") == "156****9961"


def test_mask_short():
    assert mask_phone("1234") == "****1234"
    assert mask_phone("") is None


def test_mask_text_phones():
    text = "请回电 13953756726 谢谢"
    out = mask_text_phones(text)
    assert "13953756726" not in out
    assert "139****6726" in out
