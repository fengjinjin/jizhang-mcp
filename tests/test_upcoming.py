from datetime import date, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import text

from jizhang_mcp.db.models.recurring import RecurringRule
from jizhang_mcp.exceptions import ValidationAppError
from jizhang_mcp.services import recurring_service, upcoming_service, wishlist_service
from jizhang_mcp.util.time_util import now_local


def _rule(**kw) -> RecurringRule:
    base = dict(
        user_id=0,
        title="t",
        direction="expense",
        amount=Decimal("10.00"),
        currency="CNY",
        category_id=1,
        root_category_id=1,
        category_path="其他",
        frequency="daily",
        timezone="Asia/Shanghai",
        start_date=date(2026, 1, 1),
        next_run_date=date(2026, 1, 1),
        status="active",
    )
    base.update(kw)
    return RecurringRule(**base)


def test_monthly_31_clamps_to_month_end():
    rule = _rule(frequency="monthly", day_of_month=31, next_run_date=date(2027, 1, 31))
    got = upcoming_service.expand_occurrences(rule, date(2027, 1, 1), date(2027, 4, 30), today=date(2026, 12, 31))
    assert got == [date(2027, 1, 31), date(2027, 2, 28), date(2027, 3, 31), date(2027, 4, 30)]


def test_weekly_monday_in_range():
    rule = _rule(frequency="weekly", day_of_week=1, next_run_date=date(2026, 11, 23))
    got = upcoming_service.expand_occurrences(rule, date(2026, 11, 18), date(2026, 12, 7), today=date(2026, 11, 17))
    assert got == [date(2026, 11, 23), date(2026, 11, 30), date(2026, 12, 7)]


def test_yearly_feb_29_clamps_in_non_leap_year():
    rule = _rule(frequency="yearly", month_of_year=2, day_of_month=29, next_run_date=date(2027, 2, 28))
    got = upcoming_service.expand_occurrences(rule, date(2027, 1, 1), date(2028, 3, 1), today=date(2026, 12, 31))
    assert got == [date(2027, 2, 28), date(2028, 2, 29)]


def test_end_date_cuts_expansion():
    rule = _rule(frequency="daily", next_run_date=date(2026, 12, 1), end_date=date(2026, 12, 3))
    got = upcoming_service.expand_occurrences(rule, date(2026, 12, 1), date(2026, 12, 31), today=date(2026, 11, 30))
    assert got == [date(2026, 12, 1), date(2026, 12, 2), date(2026, 12, 3)]


def test_today_and_past_are_excluded():
    rule = _rule(frequency="daily", next_run_date=date(2026, 12, 1))
    got = upcoming_service.expand_occurrences(rule, date(2026, 11, 1), date(2026, 12, 3), today=date(2026, 12, 1))
    assert got[0] == date(2026, 12, 2)


def test_range_over_366_days_rejected():
    with pytest.raises(ValidationAppError):
        upcoming_service.check_range("2026-01-01", "2027-01-05")


def test_date_to_before_date_from_rejected():
    with pytest.raises(ValidationAppError):
        upcoming_service.check_range("2026-02-01", "2026-01-01")


async def _user_id(session, username: str) -> int:
    uid = int(await session.scalar(text("SELECT id FROM users WHERE username = :u"), {"u": username}))
    await session.rollback()
    return uid


@pytest.mark.asyncio
async def test_list_upcoming_from_db_skips_paused_and_unpriced(db_session, user_with_key):
    uid = await _user_id(db_session, user_with_key["username"])
    today = now_local().date()
    start = today + timedelta(days=1)
    end = today + timedelta(days=10)

    await recurring_service.add_rule(
        db_session,
        uid,
        {
            "title": "房租",
            "direction": "expense",
            "amount": 3000,
            "category": "住房-房租",
            "frequency": "monthly",
            "day_of_month": 1,
            "start_date": str(today),
            "catch_up_today": False,
        },
    )
    paused = await recurring_service.add_rule(
        db_session,
        uid,
        {
            "title": "健身",
            "direction": "expense",
            "amount": 200,
            "category": "娱乐",
            "frequency": "daily",
            "start_date": str(today),
            "catch_up_today": False,
        },
    )
    await db_session.execute(
        text("UPDATE recurring_rules SET status = 'paused' WHERE id = :i"), {"i": int(paused.id)}
    )
    await db_session.commit()

    await wishlist_service.add_item(db_session, uid, "耳机", estimated_price=1280, planned_at=str(start))
    await wishlist_service.add_item(db_session, uid, "裙子", planned_at=str(start))
    await wishlist_service.add_item(db_session, uid, "想要的东西", estimated_price=99)

    out = await upcoming_service.list_upcoming(db_session, uid, str(start), str(end))

    assert all(item["title"] == "房租" for item in out["recurring"]) or out["recurring"] == []
    assert all(item["title"] != "健身" for item in out["recurring"])
    assert out["recurring_total_income"] == "0.00"
    assert [i["title"] for i in out["wishlist_planned"]] == ["耳机"]
    assert out["wishlist_planned_total"] == "1280.00"
    reasons = {i["title"]: i["reason"] for i in out["wishlist_unlisted"]}
    assert reasons["裙子"] == "no_price"
    assert reasons["想要的东西"] == "no_date"
    await db_session.rollback()


@pytest.mark.asyncio
async def test_list_upcoming_rejects_long_range(db_session, user_with_key):
    uid = await _user_id(db_session, user_with_key["username"])
    with pytest.raises(ValidationAppError):
        await upcoming_service.list_upcoming(db_session, uid, "2026-01-01", "2027-06-01")
    await db_session.rollback()
