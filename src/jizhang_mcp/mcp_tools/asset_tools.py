from typing import Annotated, Literal

from fastmcp import FastMCP
from pydantic import Field

from jizhang_mcp.db.engine import get_session_factory
from jizhang_mcp.mcp_tools.boundary import mcp_boundary
from jizhang_mcp.mcp_tools.descriptions import TOOL
from jizhang_mcp.security.principal import get_principal
from jizhang_mcp.services import asset_service, finance_service
from jizhang_mcp.util.ids import IdInt

SideT = Literal["asset", "liability"]
NatureT = Literal["movable", "immovable"]


def register(mcp: FastMCP) -> None:
    @mcp.tool(name="asset_add", description=TOOL["asset_add"], annotations={"readOnlyHint": False})
    @mcp_boundary
    async def asset_add(
        category: Annotated[str, Field(description="类目路径，先用 category_list 查，例 存款、车辆、借款")],
        name: Annotated[str, Field(description="名称，1～64 字，例 招行活期")],
        value: Annotated[float, Field(description="金额，非负，例 80000.00")],
        side: Annotated[SideT, Field(description="asset 资产，liability 欠款")] = "asset",
        nature: Annotated[NatureT | None, Field(description="资产必填，自己判断：房子、车位、土地填 immovable，其余填 movable")] = None,
        counted: Annotated[bool | None, Field(description="是否参与计算，缺省时动产 true、不动产 false；车、定期、公积金这类先问用户能不能拿来付款")] = None,
        currency: Annotated[str, Field(description="三位货币码")] = "CNY",
        valued_at: Annotated[str | None, Field(description="估值日 YYYY-MM-DD，缺省今天")] = None,
        purchase_price: Annotated[float | None, Field(description="购入价，仅资产，例 180000")] = None,
        purchased_at: Annotated[str | None, Field(description="购入日期 YYYY-MM-DD，仅资产")] = None,
        attrs: Annotated[dict | None, Field(description="按类目自定的字段，如面积、车牌、利率、到期日")] = None,
        note: Annotated[str | None, Field(description="备注")] = None,
    ):
        factory = get_session_factory()
        async with factory() as session:
            return await asset_service.add_asset(
                session,
                get_principal().user_id,
                side=side,
                category=category,
                name=name,
                value=value,
                nature=nature,
                counted=counted,
                currency=currency,
                valued_at=valued_at,
                purchase_price=purchase_price,
                purchased_at=purchased_at,
                attrs=attrs,
                note=note,
            )

    @mcp.tool(name="asset_list", description=TOOL["asset_list"], annotations={"readOnlyHint": True})
    @mcp_boundary
    async def asset_list(
        side: Annotated[SideT | None, Field(description="asset 或 liability，缺省全部")] = None,
        nature: Annotated[NatureT | None, Field(description="movable 或 immovable")] = None,
        counted: Annotated[bool | None, Field(description="true 只看参与计算的，false 只看不参与的")] = None,
        limit: int = 50,
        offset: int = 0,
    ):
        factory = get_session_factory()
        async with factory() as session:
            return await asset_service.list_assets(
                session, get_principal().user_id, side, nature, counted, limit, offset
            )

    @mcp.tool(name="asset_update", description=TOOL["asset_update"], annotations={"readOnlyHint": False})
    @mcp_boundary
    async def asset_update(
        asset_id: IdInt,
        category: str | None = None,
        name: str | None = None,
        value: float | None = None,
        valued_at: str | None = None,
        nature: NatureT | None = None,
        counted: bool | None = None,
        currency: str | None = None,
        purchase_price: float | None = None,
        purchased_at: str | None = None,
        attrs: dict | None = None,
        note: str | None = None,
    ):
        patch = {
            k: v
            for k, v in {
                "category": category,
                "name": name,
                "value": value,
                "valued_at": valued_at,
                "nature": nature,
                "counted": counted,
                "currency": currency,
                "purchase_price": purchase_price,
                "purchased_at": purchased_at,
                "attrs": attrs,
                "note": note,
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
