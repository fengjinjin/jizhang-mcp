from decimal import Decimal

import pytest
from sqlalchemy import text

from jizhang_mcp.constants import ASSET_KINDS
from jizhang_mcp.exceptions import AssetNotFoundError, ValidationAppError
from jizhang_mcp.services import asset_service, finance_service
from jizhang_mcp.util.time_util import now_local


async def _user_id(session, username: str) -> int:
    uid = int(await session.scalar(text("SELECT id FROM users WHERE username = :u"), {"u": username}))
    await session.rollback()
    return uid


@pytest.mark.asyncio
async def test_asset_crud(db_session, user_with_key):
    uid = await _user_id(db_session, user_with_key["username"])

    car = await asset_service.add_asset(
        db_session, uid, "vehicle", "白色轿车", 120000, purchase_price=180000, purchased_at="2023-05-01"
    )
    assert car.kind_label == ASSET_KINDS["vehicle"]
    assert car.value == "120000.00"
    assert car.purchase_price == "180000.00"
    house = await asset_service.add_asset(db_session, uid, "property", "XX小区 两居", 3500000)
    assert house.valued_at == now_local().date().isoformat()

    listed = await asset_service.list_assets(db_session, uid, None, 50, 0)
    assert listed.total == 2
    only_cars = await asset_service.list_assets(db_session, uid, "vehicle", 50, 0)
    assert [i.name for i in only_cars.items] == ["白色轿车"]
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
async def test_asset_rejects_unknown_kind_with_candidates(db_session, user_with_key):
    uid = await _user_id(db_session, user_with_key["username"])
    with pytest.raises(ValidationAppError) as exc:
        await asset_service.add_asset(db_session, uid, "jewelry", "金项链", 5000)
    assert set(exc.value.candidates) == set(ASSET_KINDS)


@pytest.mark.asyncio
async def test_asset_rejects_negative_value(db_session, user_with_key):
    uid = await _user_id(db_session, user_with_key["username"])
    with pytest.raises(ValidationAppError):
        await asset_service.add_asset(db_session, uid, "other", "字画", -1)


@pytest.mark.asyncio
async def test_overview_flags_depreciation_and_stale_valuation(db_session, user_with_key):
    uid = await _user_id(db_session, user_with_key["username"])
    await asset_service.add_asset(
        db_session,
        uid,
        "vehicle",
        "老车",
        80000,
        valued_at="2020-01-01",
        purchase_price=160000,
        purchased_at="2019-01-01",
    )

    result = await finance_service.overview(db_session, uid)

    assert result["assets"]["count"] == 1
    assert result["assets"]["total_value"] == "80000.00"
    assert result["assets"]["stale"][0]["name"] == "老车"
    assert result["assets"]["depreciation"][0]["drop_ratio"] == 0.5
    assert any("老车" in s and "一年" in s for s in result["suggestions"])
    assert any("老车" in s and "不代表实际变现价" in s for s in result["suggestions"])
    assert "不等于净资产" in result["net_worth_note"]
    await db_session.rollback()


@pytest.mark.asyncio
async def test_overview_without_assets_prompts_and_thin_data(db_session, user_with_key):
    uid = await _user_id(db_session, user_with_key["username"])
    result = await finance_service.overview(db_session, uid)
    assert result["assets"]["count"] == 0
    assert any("固定资产" in s for s in result["suggestions"])
    assert any("条流水" in s for s in result["suggestions"])
    await db_session.rollback()


def test_suggest_negative_surplus_and_spending_rise():
    tips = finance_service._suggest(
        surplus=Decimal("-300.00"),
        income_count=1,
        entry_count=20,
        prev_expense=Decimal("1000.00"),
        expense_ratio=0.35,
        top={"category_path": "餐饮", "ratio": 0.6},
        assets={"count": 1, "stale": [], "depreciation": []},
    )
    assert any("多 300.00" in t for t in tips)
    assert any("增加了 35%" in t for t in tips)
    assert any("餐饮" in t and "60%" in t for t in tips)
    assert not any("投资" in t or "理财产品" in t for t in tips)


def test_suggest_quiet_when_nothing_unusual():
    tips = finance_service._suggest(
        surplus=Decimal("500.00"),
        income_count=2,
        entry_count=30,
        prev_expense=Decimal("900.00"),
        expense_ratio=0.0,
        top={"category_path": "交通", "ratio": 0.2},
        assets={"count": 2, "stale": [], "depreciation": []},
    )
    assert tips == ["这段时间没有明显异常，继续保持记账即可。"]
