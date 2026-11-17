from __future__ import annotations

from datetime import date
from decimal import Decimal

from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from jizhang_mcp.constants import UPCOMING_DISCLAIMER
from jizhang_mcp.db.models.recurring import RecurringRule
from jizhang_mcp.db.models.wishlist import WishlistItem
from jizhang_mcp.exceptions import ValidationAppError
from jizhang_mcp.services.recurring_service import next_occurrence, today_in_rule_tz
from jizhang_mcp.util.ids import id_str
from jizhang_mcp.util.money import money_str, quantize_money
from jizhang_mcp.util.time_util import parse_date_only

MAX_SPAN_DAYS = 366


class UpcomingOut(BaseModel):
    date_from: str
    date_to: str
    currency: str
    recurring: list[dict]
    recurring_total_income: str
    recurring_total_expense: str
    wishlist_planned: list[dict]
    wishlist_planned_total: str
    wishlist_unlisted: list[dict]
    disclaimer: str


def check_range(date_from: str, date_to: str) -> tuple[date, date]:
    df = parse_date_only(date_from)
    dt = parse_date_only(date_to)
    if dt < df:
        raise ValidationAppError("date_to 不能早于 date_from", hint="交换两个日期后重试")
    if (dt - df).days > MAX_SPAN_DAYS:
        raise ValidationAppError("查询区间不能超过 366 天", hint="拆成多次查询")
    return df, dt


def expand_occurrences(rule: RecurringRule, date_from: date, date_to: date, today: date) -> list[date]:
    out: list[date] = []
    cur = rule.next_run_date
    while cur <= date_to:
        if rule.end_date and cur > rule.end_date:
            break
        if date_from <= cur and cur > today:
            out.append(cur)
        cur = next_occurrence(rule, cur)
    return out


async def load_occurrences(
    session: AsyncSession, user_id: int, date_from: date, date_to: date, currency: str
) -> list[tuple[RecurringRule, date]]:
    rules = (
        await session.scalars(
            select(RecurringRule).where(
                RecurringRule.user_id == user_id,
                RecurringRule.deleted_at.is_(None),
                RecurringRule.status == "active",
                RecurringRule.currency == currency,
                RecurringRule.next_run_date <= date_to,
            )
        )
    ).all()
    out: list[tuple[RecurringRule, date]] = []
    for rule in rules:
        if rule.end_date and rule.end_date < date_from:
            continue
        today = today_in_rule_tz(rule)
        out.extend((rule, d) for d in expand_occurrences(rule, date_from, date_to, today))
    out.sort(key=lambda pair: (pair[1], pair[0].id))
    return out


def sum_occurrences(occ: list[tuple[RecurringRule, date]]) -> tuple[Decimal, Decimal]:
    income = Decimal("0.00")
    expense = Decimal("0.00")
    for rule, _ in occ:
        if rule.direction == "income":
            income += rule.amount
        else:
            expense += rule.amount
    return quantize_money(income), quantize_money(expense)


def occurrence_out(rule: RecurringRule, d: date) -> dict:
    return {
        "rule_id": id_str(rule.id),
        "title": rule.title,
        "direction": rule.direction,
        "amount": money_str(rule.amount),
        "currency": rule.currency,
        "category_path": rule.category_path,
        "date": d.isoformat(),
    }


def _unlisted(item: WishlistItem, reason: str) -> dict:
    return {
        "wishlist_item_id": id_str(item.id),
        "title": item.title,
        "reason": reason,
        "planned_at": item.planned_at.isoformat() if item.planned_at else None,
        "estimated_price": money_str(item.estimated_price) if item.estimated_price is not None else None,
    }


async def _wishlist_part(
    session: AsyncSession, user_id: int, currency: str, date_from: date, date_to: date
) -> tuple[list[dict], Decimal, list[dict]]:
    rows = (
        await session.scalars(
            select(WishlistItem)
            .where(
                WishlistItem.user_id == user_id,
                WishlistItem.deleted_at.is_(None),
                WishlistItem.status == "wanted",
                WishlistItem.currency == currency,
            )
            .order_by(WishlistItem.planned_at, WishlistItem.id)
        )
    ).all()
    planned: list[dict] = []
    unlisted: list[dict] = []
    total = Decimal("0.00")
    for item in rows:
        if item.planned_at is None:
            unlisted.append(_unlisted(item, "no_date"))
        elif date_from <= item.planned_at <= date_to:
            if item.estimated_price is None:
                unlisted.append(_unlisted(item, "no_price"))
            else:
                planned.append(
                    {
                        "wishlist_item_id": id_str(item.id),
                        "title": item.title,
                        "planned_at": item.planned_at.isoformat(),
                        "estimated_price": money_str(item.estimated_price),
                    }
                )
                total += item.estimated_price
    return planned, quantize_money(total), unlisted


async def list_upcoming(
    session: AsyncSession, user_id: int, date_from: str, date_to: str, currency: str = "CNY"
) -> dict:
    df, dt = check_range(date_from, date_to)
    currency = currency.upper()[:3]
    occ = await load_occurrences(session, user_id, df, dt, currency)
    income, expense = sum_occurrences(occ)
    planned, planned_total, unlisted = await _wishlist_part(session, user_id, currency, df, dt)
    return UpcomingOut(
        date_from=df.isoformat(),
        date_to=dt.isoformat(),
        currency=currency,
        recurring=[occurrence_out(rule, d) for rule, d in occ],
        recurring_total_income=money_str(income),
        recurring_total_expense=money_str(expense),
        wishlist_planned=planned,
        wishlist_planned_total=money_str(planned_total),
        wishlist_unlisted=unlisted,
        disclaimer=UPCOMING_DISCLAIMER,
    ).model_dump()
