from erp_mcp.deal.normalize import (
    exclusive_end_date,
    map_deal_bill_item,
    mask_garden_name,
    resolve_date_type,
    summarize_stat_map,
)


SAMPLE_BILL = {
    "id": "deal-1",
    "number": "D20261218001",
    "saleType": "SALE",
    "saleTypeStr": "售",
    "gardenName": "示例花园1A栋2209",
    "gardenAddress": "示例市示例路1号",
    "dealDate": "2026-12-18",
    "createDate": "2026-12-18",
    "dealTotalPrice": 4600000.00,
    "unitPrice": 52272.73,
    "buildArea": 88.0,
    "roomLayout": "3室1厅1卫",
    "roomPatternStr": "3房",
    "propertyType": "APARTMENT",
    "dealOrg": {"name": "示例一组"},
    "dealPerson": {"name": "示例经纪人", "id": "p1"},
    "ownCommiss": 10000.00,
    "cusCommiss": 10000.00,
    "performance": 19000.00,
    "ownerPhone": "13800000000",
    "ownerIdCard": "IDCARD-SAMPLE",
    "ownerNames": "业主甲",
    "customerName": "客户乙",
    "signCustomerPhone": "13900000000",
    "roomListingNumber": "P000001",
    "customerSource": {"name": "示例来源"},
}


def test_mask_garden_name_strips_building_and_room() -> None:
    assert mask_garden_name("示例花园1A栋2209") == "示例花园***"
    assert mask_garden_name("样例苑2栋2701") == "样例苑***"
    assert mask_garden_name("示例中央公园") == "示例中央公园"
    assert mask_garden_name("示例花园3期") == "示例花园3期"


def test_map_deal_bill_item_keeps_analysis_fields_only() -> None:
    mapped = map_deal_bill_item(SAMPLE_BILL)
    assert mapped["gardenName"] == "示例花园***"
    assert mapped["dealTotalPrice"] == 4600000.00
    assert mapped["dealPersonName"] == "示例经纪人"
    assert mapped["roomListingNumber"] == "P000001"
    assert mapped["roomFieldsMasked"] is True
    for key in (
        "gardenAddress",
        "ownerPhone",
        "ownerIdCard",
        "ownerNames",
        "customerName",
        "signCustomerPhone",
    ):
        assert key not in mapped


def test_exclusive_end_date_and_stat_map() -> None:
    assert exclusive_end_date("2026-12-30") == "2026-12-31"
    assert resolve_date_type("成交日") == "dealDate"
    stats = summarize_stat_map(
        {
            "SALECOUNT": 2,
            "rentCount": 1,
            "recordCount": 3,
            "totalDealPrice": 9601200,
            "countSql": "select 1",
        }
    )
    assert stats["saleCount"] == 2
    assert stats["recordCount"] == 3
    assert "countSql" not in stats
