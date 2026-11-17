from __future__ import annotations

from datetime import date, datetime, timedelta
from decimal import Decimal

from sqlalchemy import case, func, select

from jizhang_mcp.constants import ASSET_KINDS, OVERVIEW_DISCLAIMER
from jizhang_mcp.db.models.ledger import LedgerEntry
from jizhang_mcp.repositories import asset_repo
from jizhang_mcp.services import stats_service
from jizhang_mcp.services.serializers import asset_to_out
from jizhang_mcp.util.money import money_str, quantize_money
from jizhang_mcp.util.time_util import iso_local, now_local

THIN_DATA_COUNT = 5
EXPENSE_RISE_RATIO = 0.2
CATEGORY_CONCENTRATION = 0.5
STALE_VALUATION_DAYS = 365
ZERO = Decimal("0.00")


async def _window_sums(session, user_id: int, currency: str, df: datetime, dt: datetime):
    row = await session.execute(
        select(
            func.coalesce(func.sum(case((LedgerEntry.direction == "income", LedgerEntry.amount), else_=0)), 0),
            func.coalesce(func.sum(case((LedgerEntry.direction == "expense", LedgerEntry.amount), else_=0)), 0),
            func.coalesce(func.sum(case((LedgerEntry.direction == "income", 1), else_=0)), 0),
            func.count(),
        ).where(
            LedgerEntry.user_id == user_id,
            LedgerEntry.deleted_at.is_(None),
            LedgerEntry.currency == currency,
            LedgerEntry.occurred_at >= df,
            LedgerEntry.occurred_at <= dt,
        )
    )
    ti, te, inc_c, ec = row.one()
    return quantize_money(ti or 0), quantize_money(te or 0), int(inc_c), int(ec)


def _assets_block(assets, currency: str, today: date) -> dict:
    same = [a for a in assets if a.currency == currency]
    total = sum((quantize_money(a.value) for a in same), ZERO)

    by_kind: dict[str, dict] = {}
    for a in same:
        slot = by_kind.setdefault(
            a.kind,
            {"kind": a.kind, "kind_label": ASSET_KINDS.get(a.kind, a.kind), "count": 0, "total": ZERO},
        )
        slot["count"] += 1
        slot["total"] += quantize_money(a.value)

    stale = []
    depreciation = []
    for a in same:
        age = (today - a.valued_at).days
        if age > STALE_VALUATION_DAYS:
            stale.append({"id": str(a.id), "name": a.name, "valued_at": a.valued_at.isoformat(), "days_ago": age})
        if a.purchase_price and a.purchase_price > 0 and a.value < a.purchase_price:
            drop = float((a.purchase_price - a.value) / a.purchase_price)
            depreciation.append(
                {
                    "id": str(a.id),
                    "name": a.name,
                    "purchase_price": money_str(a.purchase_price),
                    "value": money_str(a.value),
                    "drop_ratio": round(drop, 4),
                }
            )

    return {
        "count": len(same),
        "total_value": money_str(total),
        "by_kind": [
            {"kind": s["kind"], "kind_label": s["kind_label"], "count": s["count"], "total_value": money_str(s["total"])}
            for s in by_kind.values()
        ],
        "items": [asset_to_out(a).model_dump() for a in assets],
        "stale": stale,
        "depreciation": depreciation,
    }


def _suggest(
    *,
    surplus: Decimal,
    income_count: int,
    entry_count: int,
    prev_expense: Decimal,
    expense_ratio: float | None,
    top: dict | None,
    assets: dict,
) -> list[str]:
    tips: list[str] = []
    if entry_count < THIN_DATA_COUNT:
        tips.append(f"窗口内只有 {entry_count} 条流水，结论可信度低，先把日常支出补记上再看。")
    if entry_count > 0 and income_count == 0:
        tips.append("窗口内没有收入记录，可能是漏记，也可能发薪日不在窗口内。")
    if surplus < 0:
        tips.append(f"窗口内支出比收入多 {money_str(-surplus)}，可以用 stats_top_expenses 看看大额支出。")
    if expense_ratio is not None and expense_ratio >= EXPENSE_RISE_RATIO and prev_expense > 0:
        tips.append(f"支出比上一同长度窗口增加了 {expense_ratio:.0%}，可以用 stats_category_share 看是哪一类涨的。")
    if top and top["ratio"] >= CATEGORY_CONCENTRATION:
        tips.append(f"「{top['category_path']}」占支出 {top['ratio']:.0%}，花费比较集中。")
    if assets["count"] == 0:
        tips.append("还没有记录固定资产（车、房等），记下来之后财务概况才完整。")
    for s in assets["stale"]:
        tips.append(
            f"「{s['name']}」的估值是 {s['valued_at']} 填的，已超过一年，"
            "价值变化大的话建议用 asset_update 更新。"
        )
    for d in assets["depreciation"]:
        tips.append(
            f"「{d['name']}」按购入价 {d['purchase_price']} 算，账面估值已下降 {d['drop_ratio']:.0%}，"
            "这是按你填的数字算的，不代表实际变现价。"
        )
    if not tips:
        tips.append("这段时间没有明显异常，继续保持记账即可。")
    return tips


async def overview(session, user_id: int, recent_days: int = 30, currency: str = "CNY") -> dict:
    recent_days = max(7, min(90, recent_days))
    dt = now_local()
    df = dt - timedelta(days=recent_days)
    span = dt - df
    prev_dt = df - timedelta(seconds=1)
    prev_df = df - span - timedelta(seconds=1)

    ti, te, inc_c, ec = await _window_sums(session, user_id, currency, df, dt)
    pti, pte, _, _ = await _window_sums(session, user_id, currency, prev_df, prev_dt)
    surplus = ti - te
    expense_ratio = float((te - pte) / pte) if pte > 0 else None

    share = await stats_service.stats_category_share(
        session,
        user_id,
        date_from=iso_local(df),
        date_to=iso_local(dt),
        currency=currency,
        direction="expense",
        group_by="primary",
    )
    top = share["items"][0] if share["items"] else None

    assets = _assets_block(await asset_repo.list_all_active(session, user_id), currency, dt.date())
    suggestions = _suggest(
        surplus=surplus,
        income_count=inc_c,
        entry_count=ec,
        prev_expense=pte,
        expense_ratio=expense_ratio,
        top=top,
        assets=assets,
    )

    return {
        "currency": currency,
        "recent_days": recent_days,
        "date_from": iso_local(df),
        "date_to": iso_local(dt),
        "cashflow": {
            "total_income": money_str(ti),
            "total_expense": money_str(te),
            "surplus": money_str(surplus),
            "income_count": inc_c,
            "entry_count": ec,
            "thin_data": ec < THIN_DATA_COUNT,
        },
        "previous_window": {
            "date_from": iso_local(prev_df),
            "date_to": iso_local(prev_dt),
            "total_income": money_str(pti),
            "total_expense": money_str(pte),
        },
        "expense_change_ratio": expense_ratio,
        "top_expense_category": top,
        "assets": assets,
        "net_worth_note": "资产合计未扣除负债（房贷、车贷等目前未记录），不等于净资产。",
        "suggestions": suggestions,
        "disclaimer": OVERVIEW_DISCLAIMER,
    }
