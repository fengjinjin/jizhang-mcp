from __future__ import annotations

import json
from datetime import date, datetime, time, timedelta
from decimal import Decimal

from jizhang_mcp.constants import ASSET_NATURES, ASSET_SIDES
from jizhang_mcp.db.models.asset import Asset
from jizhang_mcp.exceptions import ValidationAppError
from jizhang_mcp.repositories import asset_repo, ledger_repo
from jizhang_mcp.services import category_service
from jizhang_mcp.services.serializers import AssetOut, ListResult, asset_to_out
from jizhang_mcp.util.money import money_str, quantize_money
from jizhang_mcp.util.time_util import get_tz, now_local, parse_date_only

ATTRS_MAX_CHARS = 2000


def check_side(side: str) -> str:
    if side not in ASSET_SIDES:
        raise ValidationAppError(
            f"side 只能是 asset 或 liability，收到 {side}",
            hint="资产用 asset，欠款用 liability",
            candidates=list(ASSET_SIDES),
        )
    return side


def _check_nature(nature: str) -> str:
    if nature not in ASSET_NATURES:
        raise ValidationAppError(
            f"nature 只能是 movable 或 immovable，收到 {nature}",
            hint="动产用 movable，不动产用 immovable",
            candidates=list(ASSET_NATURES),
        )
    return nature


def _check_name(name: str) -> str:
    name = (name or "").strip()
    if not 1 <= len(name) <= 64:
        raise ValidationAppError("名称长度需在 1 到 64 字之间")
    return name


def _check_money(value, field: str) -> Decimal:
    q = quantize_money(value)
    if q < 0:
        raise ValidationAppError(f"{field} 不能为负数，欠款也用正数并把 side 设为 liability")
    return q


def _check_attrs(attrs: dict | None) -> dict:
    if attrs is None:
        return {}
    if not isinstance(attrs, dict):
        raise ValidationAppError("attrs 必须是对象")
    if len(json.dumps(attrs, ensure_ascii=False)) > ATTRS_MAX_CHARS:
        raise ValidationAppError(f"attrs 过长，最多 {ATTRS_MAX_CHARS} 字符")
    return attrs


def _side_fields(side: str, nature: str | None, counted: bool | None) -> tuple[str | None, bool | None]:
    if side == "liability":
        if nature is not None or counted is not None:
            raise ValidationAppError("欠款没有动产/不动产与参与计算的标签，去掉 nature、counted")
        return None, None
    if nature is None:
        raise ValidationAppError(
            "资产需要指定 nature",
            hint="自己判断后重新调用，不用为这个问用户：房子、车位、土地这类填 immovable，其余填 movable",
            candidates=list(ASSET_NATURES),
        )
    nature = _check_nature(nature)
    resolved_counted = (nature == "movable") if counted is None else bool(counted)
    return nature, resolved_counted


async def _with_flows(
    session,
    user_id: int,
    assets: list[Asset],
    resolution: str | None = None,
) -> list[AssetOut]:
    today = now_local().date()
    tz = get_tz()
    cache: dict[tuple[str, date], Decimal] = {}
    outs: list[AssetOut] = []
    for a in assets:
        flow = None
        if a.side == "asset":
            key = (a.currency, a.valued_at)
            if key not in cache:
                since = datetime.combine(a.valued_at + timedelta(days=1), time.min, tzinfo=tz)
                cache[key] = await ledger_repo.net_flow_since(session, user_id, a.currency, since)
            flow = cache[key]
        outs.append(asset_to_out(a, today=today, net_flow=flow, resolution=resolution))
    return outs


async def add_asset(
    session,
    user_id: int,
    *,
    side: str,
    category: str,
    name: str,
    value,
    nature: str | None = None,
    counted: bool | None = None,
    currency: str = "CNY",
    valued_at: str | None = None,
    purchase_price=None,
    purchased_at: str | None = None,
    attrs: dict | None = None,
    note: str | None = None,
) -> AssetOut:
    check_side(side)
    if side == "liability" and (purchase_price is not None or purchased_at):
        raise ValidationAppError("欠款没有购入价与购入日期")
    nature_v, counted_v = _side_fields(side, nature, counted)
    resolved = await category_service.resolve_or_create(session, user_id, side, category)
    asset = Asset(
        user_id=user_id,
        side=side,
        category_id=resolved.category.id,
        root_category_id=resolved.root.id,
        category_path=resolved.path,
        nature=nature_v,
        counted=counted_v,
        name=_check_name(name),
        currency=(currency or "CNY").upper()[:3],
        value=_check_money(value, "value"),
        valued_at=parse_date_only(valued_at) if valued_at else now_local().date(),
        purchase_price=_check_money(purchase_price, "purchase_price") if purchase_price is not None else None,
        purchased_at=parse_date_only(purchased_at) if purchased_at else None,
        attrs=_check_attrs(attrs),
        note=note,
    )
    session.add(asset)
    await session.commit()
    await session.refresh(asset)
    return (await _with_flows(session, user_id, [asset], resolved.resolution))[0]


async def list_assets(
    session,
    user_id: int,
    side: str | None,
    nature: str | None,
    counted: bool | None,
    limit: int,
    offset: int,
) -> ListResult:
    limit = min(limit, 200)
    if side:
        check_side(side)
    if nature:
        _check_nature(nature)
    rows, total = await asset_repo.list_assets(session, user_id, side, nature, counted, limit, offset)
    return ListResult(
        total=total,
        limit=limit,
        offset=offset,
        has_more=offset + limit < total,
        truncated=False,
        items=await _with_flows(session, user_id, rows),
    )


async def get_asset(session, user_id: int, asset_id: int) -> AssetOut:
    row = await asset_repo.get_asset(session, user_id, asset_id)
    return (await _with_flows(session, user_id, [row]))[0]


async def update_asset(session, user_id: int, asset_id: int, patch: dict) -> AssetOut:
    asset = await asset_repo.get_asset(session, user_id, asset_id)
    resolution = None
    if "category" in patch:
        resolved = await category_service.resolve_or_create(session, user_id, asset.side, patch["category"])
        asset.category_id = resolved.category.id
        asset.root_category_id = resolved.root.id
        asset.category_path = resolved.path
        resolution = resolved.resolution
    if "nature" in patch:
        if asset.side != "asset":
            raise ValidationAppError("欠款没有动产/不动产标签")
        asset.nature = _check_nature(patch["nature"])
    if "counted" in patch:
        if asset.side != "asset":
            raise ValidationAppError("欠款没有参与计算的标签")
        asset.counted = bool(patch["counted"])
    if "name" in patch:
        asset.name = _check_name(patch["name"])
    if "value" in patch:
        asset.value = _check_money(patch["value"], "value")
        if "valued_at" not in patch:
            asset.valued_at = now_local().date()
    if "valued_at" in patch:
        asset.valued_at = parse_date_only(patch["valued_at"])
    if "purchase_price" in patch:
        asset.purchase_price = _check_money(patch["purchase_price"], "purchase_price")
    if "purchased_at" in patch:
        asset.purchased_at = parse_date_only(patch["purchased_at"])
    if "currency" in patch:
        asset.currency = patch["currency"].upper()[:3]
    if "attrs" in patch:
        asset.attrs = _check_attrs(patch["attrs"])
    if "note" in patch:
        asset.note = patch["note"]
    await session.commit()
    await session.refresh(asset)
    return (await _with_flows(session, user_id, [asset], resolution))[0]


async def delete_asset(session, user_id: int, asset_id: int) -> AssetOut:
    row = await asset_repo.soft_delete(session, user_id, asset_id)
    out = asset_to_out(row, deleted=True)
    await session.commit()
    return out


def _block(outs: list[AssetOut]) -> dict:
    total = sum((Decimal(o.value) for o in outs), Decimal("0.00"))
    return {
        "total_value": money_str(quantize_money(total)),
        "count": len(outs),
        "items": [o.model_dump() for o in outs],
    }


async def overview_block(session, user_id: int, currency: str) -> dict:
    rows = [a for a in await asset_repo.list_all_active(session, user_id) if a.currency == currency]
    outs = await _with_flows(session, user_id, rows)
    counted = [o for o in outs if o.side == "asset" and o.counted]
    uncounted = [o for o in outs if o.side == "asset" and not o.counted]
    debts = [o for o in outs if o.side == "liability"]
    return {
        "counted": _block(counted),
        "not_counted": _block(uncounted),
        "liabilities": _block(debts),
    }
