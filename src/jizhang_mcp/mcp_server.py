from fastmcp import FastMCP
from mcp.types import ToolAnnotations

from jizhang_mcp import __version__
from jizhang_mcp.mcp_tools.descriptions import MCP_INSTRUCTIONS
from jizhang_mcp.middleware.mcp_auth import McpAuthMiddleware
from jizhang_mcp.middleware.mcp_protocol import McpProductProtocolMiddleware

mcp = FastMCP(
    "jizhang",
    version=__version__,
    instructions=MCP_INSTRUCTIONS,
    middleware=[McpProductProtocolMiddleware(), McpAuthMiddleware()],
)

RO = ToolAnnotations(readOnlyHint=True, destructiveHint=False)
RW = ToolAnnotations(readOnlyHint=False, destructiveHint=False)
DEST = ToolAnnotations(readOnlyHint=False, destructiveHint=True)


def _register_tools() -> None:
    from jizhang_mcp.mcp_tools import (  # noqa: WPS433
        asset_tools,
        auth_tools,
        category_tools,
        finance_tools,
        ledger_tools,
        recurring_tools,
        stats_tools,
        wishlist_tools,
    )

    auth_tools.register(mcp)
    ledger_tools.register(mcp)
    stats_tools.register(mcp)
    wishlist_tools.register(mcp)
    recurring_tools.register(mcp)
    category_tools.register(mcp)
    asset_tools.register(mcp)
    finance_tools.register(mcp)


_register_tools()
