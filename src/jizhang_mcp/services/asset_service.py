from __future__ import annotations

from decimal import Decimal

from jizhang_mcp.constants import ASSET_KINDS
from jizhang_mcp.db.models.asset import Asset
from jizhang_mcp.exceptions import ValidationAppError
from jizhang_mcp.repositories import asset_repo
from jizhang_mcp.services.serializers import AssetOut, ListResult, asset_to_out
from jizhang_mcp.util.money import quantize_money
from jizhang_mcp.util.time_util import now_local, parse_date_only


def check_kind(kind: str) -> str:
    if kind not in ASSET_KINDS:
        raise ValidationAppError(
            f"未知资产类型: {kind}",
            hint="从 candidates 里选一个类型",
            candidates=list(ASSET_KINDS),
        )
    return kind


def _check_name(name: str) -> str:
    name = (name or "").strip()
    if not 1 <= len(name) <= 64:
        raise ValidationAppError("名称长度需在 1 到 64 字之间")
    return name


def _check_money(value, field: str) -> Decimal:
    q = quantize_money(value)
    if q < 0:
        raise ValidationAppError(f"{field} 不能为负数")
    return q


async def add_asset(session, user_id: int, kind: str, name: str, value, **fields) -> AssetOut:
    asset = Asset(
        user_id=user_id,
        kind=check_kind(kind),
        name=_check_name(name),
        currency=(fields.get("currency") or "CNY").upper()[:3],
        value=_check_money(value, "value"),
        valued_at=parse_date_only(fields["valued_at"]) if fields.get("valued_at") else now_local().date(),
        purchase_price=_check_money(fields["purchase_price"], "purchase_price")
        if fields.get("purchase_price") is not None
        else None,
        purchased_at=parse_date_only(fields["purchased_at"]) if fields.get("purchased_at") else None,
        note=fields.get("note"),
    )
    session.add(asset)
    await session.commit()
    await session.refresh(asset)
    return asset_to_out(asset)


async def list_assets(session, user_id: int, kind: str | None, limit: int, offset: int) -> ListResult:
    limit = min(limit, 200)
    if kind:
        check_kind(kind)
    rows, total = await asset_repo.list_assets(session, user_id, kind, limit, offset)
    return ListResult(
        total=total,
        limit=limit,
        offset=offset,
        has_more=offset + limit < total,
        truncated=False,
        items=[asset_to_out(r) for r in rows],
    )


async def get_asset(session, user_id: int, asset_id: int) -> AssetOut:
    return asset_to_out(await asset_repo.get_asset(session, user_id, asset_id))


async def update_asset(session, user_id: int, asset_id: int, patch: dict) -> AssetOut:
    asset = await asset_repo.get_asset(session, user_id, asset_id)
    value_changed = "value" in patch and patch["value"] is not None
    for k, v in patch.items():
        if v is None:
            continue
        if k == "kind":
            asset.kind = check_kind(v)
        elif k == "name":
            asset.name = _check_name(v)
        elif k == "value":
            asset.value = _check_money(v, "value")
        elif k == "purchase_price":
            asset.purchase_price = _check_money(v, "purchase_price")
        elif k == "valued_at":
            asset.valued_at = parse_date_only(v)
        elif k == "purchased_at":
            asset.purchased_at = parse_date_only(v)
        elif k == "currency":
            asset.currency = v.upper()[:3]
        elif k == "note":
            asset.note = v
    # 改了金额却没给日期，视为今天重新估值
    if value_changed and "valued_at" not in patch:
        asset.valued_at = now_local().date()
    await session.commit()
    await session.refresh(asset)
    return asset_to_out(asset)


async def delete_asset(session, user_id: int, asset_id: int) -> AssetOut:
    row = await asset_repo.soft_delete(session, user_id, asset_id)
    out = asset_to_out(row, deleted=True)
    await session.commit()
    return out
