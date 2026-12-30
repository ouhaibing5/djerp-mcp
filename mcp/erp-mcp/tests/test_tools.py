import asyncio

from erp_mcp.server import mcp


def test_combined_server_exposes_call_qc_and_integral_tools():
    tools = asyncio.run(mcp.list_tools())
    names = {tool.name for tool in tools}
    assert names == {
        "search_call_records",
        "scan_call_violations",
        "search_persons",
        "list_integral_jobsets",
        "query_integral_stats",
    }
