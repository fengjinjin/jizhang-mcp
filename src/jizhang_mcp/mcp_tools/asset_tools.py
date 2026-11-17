from fastmcp import FastMCP

from jizhang_mcp.db.engine import get_session_factory
from jizhang_mcp.mcp_tools.boundary import mcp_boundary
from jizhang_mcp.mcp_tools.descriptions import TOOL
from jizhang_mcp.security.principal import get_principal
from jizhang_mcp.services import asset_service, finance_service
from jizhang_mcp.util.ids import IdInt


def register(mcp: FastMCP) -> None:
    @mcp.tool(name="asset_add", description=TOOL["asset_add"], annotations={"readOnlyHint": False})
    @mcp_boundary
    async def asset_add(
        kind: str,
        name: str,
        value: float,
        currency: str = "CNY",
        valued_at: str | None = None,
        purchase_price: float | None = None,
        purchased_at: str | None = None,
        note: str | None = None,
    ):
        factory = get_session_factory()
        async with factory() as session:
            return await asset_service.add_asset(
                session,
                get_principal().user_id,
                kind,
                name,
                value,
                currency=currency,
                valued_at=valued_at,
                purchase_price=purchase_price,
                purchased_at=purchased_at,
                note=note,
            )

    @mcp.tool(name="asset_list", description=TOOL["asset_list"], annotations={"readOnlyHint": True})
    @mcp_boundary
    async def asset_list(kind: str | None = None, limit: int = 50, offset: int = 0):
        factory = get_session_factory()
        async with factory() as session:
            return await asset_service.list_assets(session, get_principal().user_id, kind, limit, offset)

    @mcp.tool(name="asset_get", description=TOOL["asset_get"], annotations={"readOnlyHint": True})
    @mcp_boundary
    async def asset_get(asset_id: IdInt):
        factory = get_session_factory()
        async with factory() as session:
            return await asset_service.get_asset(session, get_principal().user_id, asset_id)

    @mcp.tool(name="asset_update", description=TOOL["asset_update"], annotations={"readOnlyHint": False})
    @mcp_boundary
    async def asset_update(
        asset_id: IdInt,
        kind: str | None = None,
        name: str | None = None,
        value: float | None = None,
        valued_at: str | None = None,
        purchase_price: float | None = None,
        purchased_at: str | None = None,
        note: str | None = None,
        currency: str | None = None,
    ):
        patch = {
            k: v
            for k, v in {
                "kind": kind,
                "name": name,
                "value": value,
                "valued_at": valued_at,
                "purchase_price": purchase_price,
                "purchased_at": purchased_at,
                "note": note,
                "currency": currency,
            }.items()
            if v is not None
        }
        factory = get_session_factory()
        async with factory() as session:
            return await asset_service.update_asset(session, get_principal().user_id, asset_id, patch)

    @mcp.tool(name="asset_delete", description=TOOL["asset_delete"], annotations={"destructiveHint": True})
    @mcp_boundary
    async def asset_delete(asset_id: IdInt):
        factory = get_session_factory()
        async with factory() as session:
            return await asset_service.delete_asset(session, get_principal().user_id, asset_id)

    @mcp.tool(name="finance_overview", description=TOOL["finance_overview"], annotations={"readOnlyHint": True})
    @mcp_boundary
    async def finance_overview(recent_days: int = 30, currency: str = "CNY"):
        factory = get_session_factory()
        async with factory() as session:
            return await finance_service.overview(
                session, get_principal().user_id, recent_days=recent_days, currency=currency
            )