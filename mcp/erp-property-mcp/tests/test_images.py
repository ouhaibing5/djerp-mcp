"""房源图片映射与 CDN 拼接单测。"""

from __future__ import annotations

from erp_property_mcp.services.images import build_image_full_url, map_image_item


def test_build_image_full_url_relative() -> None:
    url = build_image_full_url(
        "dcm_other8/abc/broker/listingImage/a.jpeg",
        cdn_base="https://imgcdn3.dingjianyun.com/images/",
    )
    assert (
        url
        == "https://imgcdn3.dingjianyun.com/images/dcm_other8/abc/broker/listingImage/a.jpeg"
    )


def test_build_image_full_url_absolute_passthrough() -> None:
    absolute = "https://cdn.example.com/x.jpg"
    assert build_image_full_url(absolute, cdn_base="https://imgcdn3.dingjianyun.com/images/") == absolute


def test_map_image_item_strips_uploader_and_sets_label() -> None:
    raw = {
        "id": "img1",
        "name": "客厅",
        "url": "dcm_other8/x/a.jpeg",
        "imageType": "ROOMFIGURE",
        "listingImageTypeEnumStr": "客厅",
        "isCover": 1,
        "sort": 2,
        "checkResult": "PASS",
        "upLoadPerson": {"phone": "13800000000", "password": "secret"},
    }
    mapped = map_image_item(raw, cdn_base="https://imgcdn3.dingjianyun.com/images/")
    assert mapped["fullUrl"].endswith("/dcm_other8/x/a.jpeg")
    assert mapped["label"] == "客厅"
    assert mapped["isCover"] is True
    assert "upLoadPerson" not in mapped
    assert "phone" not in mapped
