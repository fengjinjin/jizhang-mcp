import pytest
from sqlalchemy import text

from jizhang_mcp.services import ledger_service, wishlist_service


async def _user_id(session, username: str) -> int:
    uid = int(await session.scalar(text("SELECT id FROM users WHERE username = :u"), {"u": username}))
    await session.rollback()
    return uid


@pytest.mark.asyncio
async def test_wishlist_crud(api_client, user_with_key):
    token = user_with_key["token"]
    created = await api_client.post(
        "/api/v1/wishlist/items",
        headers={"Authorization": f"Bearer {token}"},
        json={"title": "耳机", "estimated_price": 1280},
    )
    assert created.status_code == 201
    item_id = created.json()["id"]
    deleted = await api_client.delete(
        f"/api/v1/wishlist/items/{item_id}",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert deleted.status_code == 200
    assert deleted.json().get("deleted") is True


@pytest.mark.asyncio
async def test_wishlist_evaluate_returns_facts_without_verdict(db_session, user_with_key):
    uid = await _user_id(db_session, user_with_key["username"])
    await ledger_service.add_entry(
        db_session, uid, direction="income", amount=5000, category="工资", occurred_at=None
    )
    await ledger_service.add_entry(
        db_session, uid, direction="expense", amount=1200, category="餐饮", occurred_at=None
    )
    item = await wishlist_service.add_item(db_session, uid, "耳机", estimated_price=1280)

    data = (await wishlist_service.evaluate(db_session, uid, wishlist_item_id=int(item.id))).model_dump()

    for key in (
        "coverage_ratio",
        "remaining_after_purchase",
        "days_of_surplus_needed",
        "wanted_coverage_ratio",
        "thin_data",
        "income_warning",
    ):
        assert key not in data
    assert data["total_income"] == "5000.00"
    assert data["total_expense"] == "1200.00"
    assert data["surplus"] == "3800.00"
    assert data["item"]["estimated_price"] == "1280.00"
    assert data["wanted_total"] == "1280.00"
    await db_session.rollback()
