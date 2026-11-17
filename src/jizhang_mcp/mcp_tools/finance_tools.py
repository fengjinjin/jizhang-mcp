from typing import Annotated

from fastmcp import FastMCP
from pydantic import Field

from jizhang_mcp.db.engine import get_session_factory
from jizhang_mcp.mcp_tools.boundary import mcp_boundary
from jizhang_mcp.mcp_tools.descriptions import TOOL
from jizhang_mcp.security.principal import get_principal
from jizhang_mcp.services import upcoming_service


def register(mcp: FastMCP) -> None:
    @mcp.tool(name="finance_upcoming", description=TOOL["finance_upcoming"], annotations={"readOnlyHint": True})
    @mcp_boundary
    async def finance_upcoming(
        date_from: Annotated[str, Field(description="开始日期 YYYY-MM-DD，例 2026-11-18")],
        date_to: Annotated[str, Field(description="结束日期 YYYY-MM-DD，与开始相隔不超过 366 天")],
        currency: Annotated[str, Field(description="三位货币码")] = "CNY",
    ):
        factory = get_session_factory()
        async with factory() as session:
            return await upcoming_service.list_upcoming(
                session, get_principal().user_id, date_from, date_to, currency=currency
            )
