import asyncio

from erp_mcp.server import mcp


def test_combined_server_exposes_all_erp_tools():
    tools = asyncio.run(mcp.list_tools())
    names = {tool.name for tool in tools}
    assert names == {
        "search_call_records",
        "scan_call_violations",
        "search_persons",
        "list_integral_jobsets",
        "query_integral_stats",
        "sync_erp_listings",
        "get_erp_listing_sync_status",
        "search_erp_listings",
        "get_erp_listing_status_counts",
        "get_erp_listing_images",
        "search_erp_deals",
        "search_erp_deal_reports",
    }
