from decimal import Decimal

import pytest
from sqlalchemy import text

from jizhang_mcp.exceptions import AssetNotFoundError, ValidationAppError
from jizhang_mcp.services import asset_service, ledger_service
from jizhang_mcp.util.time_util import now_local


async def _user_id(session, username: str) -> int:
    uid = int(await session.scalar(text("SELECT id FROM users WHERE username = :u"), {"u": username}))
    await session.rollback()
    return uid


@pytest.mark.asyncio
async def test_asset_crud_and_default_counted_from_nature(db_session, user_with_key):
    uid = await _user_id(db_session, user_with_key["username"])

    car = await asset_service.add_asset(
        db_session, uid, side="asset", category="车辆", name="白色轿车", value=120000,
        nature="movable", purchase_price=180000, purchased_at="2023-05-01",
    )
    assert car.category_path == "车辆"
    assert car.nature == "movable"
    assert car.counted is True
    assert car.value == "120000.00"
    assert car.purchase_price == "180000.00"

    house = await asset_service.add_asset(
        db_session, uid, side="asset", category="房产", name="XX 小区 两居", value=3500000,
        nature="immovable",
    )
    assert house.counted is False
    await db_session.rollback()

    listed = await asset_service.list_assets(db_session, uid, "asset", None, None, 50, 0)
    assert listed.total == 2
    only_counted = await asset_service.list_assets(db_session, uid, "asset", None, True, 50, 0)
    assert [i.name for i in only_counted.items] == ["白色轿车"]
    await db_session.rollback()

    updated = await asset_service.update_asset(db_session, uid, int(car.id), {"value": 98000})
    assert updated.value == "98000.00"
    assert updated.valued_at == now_local().date().isoformat()

    deleted = await asset_service.delete_asset(db_session, uid, int(car.id))
    assert deleted.deleted is True
    with pytest.raises(AssetNotFoundError):
        await asset_service.get_asset(db_session, uid, int(car.id))
    await db_session.rollback()


@pytest.mark.asyncio
async def test_explicit_counted_overrides_default(db_session, user_with_key):
    uid = await _user_id(db_session, user_with_key["username"])
    fixed = await asset_service.add_asset(
        db_session, uid, side="asset", category="存款", name="定期存款", value=50000,
        nature="movable", counted=False,
    )
    assert fixed.counted is False
    await db_session.rollback()


@pytest.mark.asyncio
async def test_asset_without_nature_is_rejected_without_asking_user(db_session, user_with_key):
    uid = await _user_id(db_session, user_with_key["username"])
    with pytest.raises(ValidationAppError) as exc:
        await asset_service.add_asset(db_session, uid, side="asset", category="存款", name="活期", value=1000)
    assert exc.value.requires_user_input is False
    assert set(exc.value.candidates) == {"movable", "immovable"}
    await db_session.rollback()


@pytest.mark.asyncio
async def test_liability_has_no_nature_or_counted(db_session, user_with_key):
    uid = await _user_id(db_session, user_with_key["username"])
    debt = await asset_service.add_asset(
        db_session, uid, side="liability", category="借款", name="欠老王", value=2000,
    )
    assert debt.side == "liability"
    assert debt.nature is None
    assert debt.counted is None
    assert debt.ledger_net_since_valued_at is None

    with pytest.raises(ValidationAppError):
        await asset_service.add_asset(
            db_session, uid, side="liability", category="借款", name="欠小李", value=100, nature="movable",
        )
    await db_session.rollback()


@pytest.mark.asyncio
async def test_negative_value_rejected(db_session, user_with_key):
    uid = await _user_id(db_session, user_with_key["username"])
    with pytest.raises(ValidationAppError):
        await asset_service.add_asset(
            db_session, uid, side="asset", category="其他", name="字画", value=-1, nature="movable",
        )
    await db_session.rollback()


@pytest.mark.asyncio
async def test_attrs_is_stored_as_object_and_size_limited(db_session, user_with_key):
    uid = await _user_id(db_session, user_with_key["username"])
    fixed = await asset_service.add_asset(
        db_session, uid, side="asset", category="存款", name="定期", value=10000, nature="movable",
        attrs={"rate": "2.1%", "maturity": "2027-06-30"},
    )
    assert fixed.attrs == {"rate": "2.1%", "maturity": "2027-06-30"}
    with pytest.raises(ValidationAppError):
        await asset_service.add_asset(
            db_session, uid, side="asset", category="存款", name="超长", value=1, nature="movable",
            attrs={"note": "x" * 2500},
        )
    await db_session.rollback()


@pytest.mark.asyncio
async def test_net_flow_counts_only_after_valuation_day(db_session, user_with_key):
    uid = await _user_id(db_session, user_with_key["username"])
    asset = await asset_service.add_asset(
        db_session, uid, side="asset", category="存款", name="招行活期", value=10000,
        nature="movable", valued_at="2026-11-10",
    )
    await ledger_service.add_entry(db_session, uid, direction="expense", amount=100, category="餐饮", occurred_at="2026-11-10")
    await ledger_service.add_entry(db_session, uid, direction="income", amount=500, category="工资", occurred_at="2026-11-11")
    await ledger_service.add_entry(db_session, uid, direction="expense", amount=200, category="交通", occurred_at="2026-11-12")
    fresh = await asset_service.get_asset(db_session, uid, int(asset.id))
    assert fresh.ledger_net_since_valued_at == "300.00"
    await db_session.rollback()


@pytest.mark.asyncio
async def test_fallback_category_for_asset(db_session, user_with_key):
    uid = await _user_id(db_session, user_with_key["username"])
    art = await asset_service.add_asset(
        db_session, uid, side="asset", category="字画", name="山水", value=8000, nature="movable",
    )
    assert art.category_path == "其他-字画"
    assert art.category_resolution == "fallback_other"
    await db_session.rollback()


@pytest.mark.asyncio
async def test_update_category_must_stay_in_side(db_session, user_with_key):
    uid = await _user_id(db_session, user_with_key["username"])
    car = await asset_service.add_asset(
        db_session, uid, side="asset", category="车辆", name="车", value=1000, nature="movable",
    )
    updated = await asset_service.update_asset(db_session, uid, int(car.id), {"category": "房产"})
    assert updated.category_path == "房产"
    await db_session.rollback()


@pytest.mark.asyncio
async def test_overview_block_splits_counted_and_liabilities(db_session, user_with_key):
    uid = await _user_id(db_session, user_with_key["username"])
    await asset_service.add_asset(db_session, uid, side="asset", category="存款", name="活期", value=8000, nature="movable")
    await asset_service.add_asset(db_session, uid, side="asset", category="房产", name="两居", value=3000000, nature="immovable")
    await asset_service.add_asset(db_session, uid, side="liability", category="借款", name="欠朋友", value=500)
    block = await asset_service.overview_block(db_session, uid, "CNY")
    assert block["counted"]["total_value"] == "8000.00"
    assert block["not_counted"]["total_value"] == "3000000.00"
    assert block["liabilities"]["total_value"] == "500.00"
    assert Decimal(block["counted"]["total_value"]) == Decimal("8000")
    await db_session.rollback()
