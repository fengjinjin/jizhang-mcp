import pytest
from sqlalchemy import text

from jizhang_mcp.services import category_service


async def _user_id(session, username: str) -> int:
    uid = int(await session.scalar(text("SELECT id FROM users WHERE username = :u"), {"u": username}))
    await session.rollback()
    return uid


@pytest.mark.asyncio
async def test_asset_and_liability_defaults_seeded_on_register(api_client, user_with_key):
    token = user_with_key["token"]
    headers = {"Authorization": f"Bearer {token}"}

    asset = await api_client.get("/api/v1/categories", params={"direction": "asset"}, headers=headers)
    assert asset.status_code == 200
    assert [n["name"] for n in asset.json()["asset"]] == ["存款", "公积金", "车辆", "房产", "借出", "押金", "其他"]

    liability = await api_client.get("/api/v1/categories", params={"direction": "liability"}, headers=headers)
    assert [n["name"] for n in liability.json()["liability"]] == ["借款", "信用卡", "其他"]


@pytest.mark.asyncio
async def test_default_category_list_excludes_asset_and_liability(api_client, user_with_key):
    token = user_with_key["token"]
    resp = await api_client.get("/api/v1/categories", headers={"Authorization": f"Bearer {token}"})
    body = resp.json()
    assert set(body.keys()) == {"expense", "income"}


@pytest.mark.asyncio
async def test_asset_direction_does_not_use_income_alias(db_session, user_with_key):
    uid = await _user_id(db_session, user_with_key["username"])
    result = await category_service.resolve_or_create(db_session, uid, "asset", "工资")
    assert result.resolution == "fallback_other"
    assert result.path == "其他-工资"
    await db_session.rollback()


@pytest.mark.asyncio
async def test_asset_exact_root_resolves(db_session, user_with_key):
    uid = await _user_id(db_session, user_with_key["username"])
    result = await category_service.resolve_or_create(db_session, uid, "asset", "存款")
    assert result.resolution == "exact"
    assert result.path == "存款"
    assert result.root.direction == "asset"
    await db_session.rollback()


@pytest.mark.asyncio
async def test_liability_fallback_creates_child_under_other(db_session, user_with_key):
    uid = await _user_id(db_session, user_with_key["username"])
    result = await category_service.resolve_or_create(db_session, uid, "liability", "小王")
    assert result.path == "其他-小王"
    assert result.resolution == "fallback_other"
    await db_session.rollback()
