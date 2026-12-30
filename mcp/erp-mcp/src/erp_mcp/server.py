from __future__ import annotations

from dotenv import load_dotenv
from mcp.server.mcpserver import MCPServer

from erp_mcp.call_qc.tools import register_tools as register_call_qc_tools
from erp_mcp.config import ENV_FILE
from erp_mcp.deal.tools import register_tools as register_deal_tools
from erp_mcp.integral.tools import register_tools as register_integral_tools
from erp_mcp.property.tools import register_tools as register_property_tools
from erp_mcp.transport import run_mcp

load_dotenv(ENV_FILE)

mcp = MCPServer("erp")
register_call_qc_tools(mcp)
register_integral_tools(mcp)
register_property_tools(mcp)
register_deal_tools(mcp)


def run() -> None:
    run_mcp(mcp, default_port=8765)
