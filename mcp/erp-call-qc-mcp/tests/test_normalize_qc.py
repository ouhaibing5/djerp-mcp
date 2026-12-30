import json

from erp_call_qc_mcp.normalize import extract_transcript, summarize_call_record
from erp_call_qc_mcp.qc_rules import annotate_record_qc, scan_transcript_violations


def test_extract_transcript_json():
    payload = {
        "Sentences": [
            {"Text": "你好，我想问一下房子。"},
            {"Text": "请回电13953756726。"},
        ]
    }
    t = extract_transcript(json.dumps(payload, ensure_ascii=False))
    assert t["sentenceCount"] == 2
    assert "13953756726" not in t["fullText"]
    assert "139****6726" in t["fullText"]


def test_summarize_masks_phones():
    item = {
        "id": "r1",
        "caller": "15668199961",
        "callee": "13953756726",
        "personName": "刘海平 ",
        "dialSourceType": {"name": "售盘", "value": "LISTING_SALE"},
        "checkRecordStatus": {"name": "待处理", "value": "HANDLEING"},
        "duration": 106,
        "recordText": json.dumps(
            {"Sentences": [{"Text": "你好，房子还在卖吗？"}]},
            ensure_ascii=False,
        ),
    }
    row = summarize_call_record(item, include_transcript=True)
    assert row["callerMasked"] == "156****9961"
    assert row["calleeMasked"] == "139****6726"
    assert "caller" not in row
    assert row["dialSourceType"] == "售盘"
    assert row["transcript"]["sentenceCount"] == 1


def test_scan_ask_phone():
    hits = scan_transcript_violations("我给你把电话号码记下来，你报一下手机号")
    codes = {h["code"] for h in hits}
    assert "ASK_PHONE" in codes


def test_scan_ask_phone_no_false_call_me():
    # 「给我打电话」是正常约定回电，不应命中 ASK_PHONE
    hits = scan_transcript_violations("如果有朋友要买房子，你可以给我打电话。好的再见。")
    codes = {h["code"] for h in hits}
    assert "ASK_PHONE" not in codes


def test_scan_wechat():
    hits = scan_transcript_violations("你可以加我微信，我告诉你钥匙的位置")
    codes = {h["code"] for h in hits}
    assert "ASK_WECHAT" in codes
    assert "ASK_KEY_PASSWORD" in codes


def test_annotate_risk():
    row = {
        "transcript": {
            "fullText": "你把房东电话给我一下",
            "sentences": [],
            "sentenceCount": 1,
        }
    }
    out = annotate_record_qc(row)
    assert out["riskLevel"] == "high"
    assert out["violationCount"] >= 1
