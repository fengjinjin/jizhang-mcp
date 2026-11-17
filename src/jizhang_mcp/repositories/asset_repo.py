from decimal import Decimal

from sqlalchemy import and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from jizhang_mcp.db.models.asset import Asset
from jizhang_mcp.exceptions import AssetNotFoundError
from jizhang_mcp.util.time_util import utcnow


def _active(user_id: int):
    return and_(Asset.user_id == user_id, Asset.deleted_at.is_(None))


async def get_asset(session: AsyncSession, user_id: int, asset_id: int) -> Asset:
    row = await session.scalar(select(Asset).where(_active(user_id), Asset.id == asset_id))
    if row is None:
        raise AssetNotFoundError("资产不存在")
    return row


async def list_assets(
    session: AsyncSession,
    user_id: int,
    side: str | None,
    nature: str | None,
    counted: bool | None,
    limit: int,
    offset: int,
) -> tuple[list[Asset], int]:
    cond = [_active(user_id)]
    if side:
        cond.append(Asset.side == side)
    if nature:
        cond.append(Asset.nature == nature)
    if counted is not None:
        cond.append(Asset.counted.is_(counted))
    where = and_(*cond)
    total = int(await session.scalar(select(func.count()).select_from(Asset).where(where)) or 0)
    stmt = (
        select(Asset)
        .where(where)
        .order_by(Asset.side, Asset.category_path, Asset.id.desc())
        .limit(limit)
        .offset(offset)
    )
    return list((await session.scalars(stmt)).all()), total


async def list_all_active(session: AsyncSession, user_id: int) -> list[Asset]:
    stmt = select(Asset).where(_active(user_id)).order_by(Asset.side, Asset.category_path, Asset.id)
    return list((await session.scalars(stmt)).all())


async def counted_asset_total(session: AsyncSession, user_id: int, currency: str) -> Decimal:
    total = await session.scalar(
        select(func.coalesce(func.sum(Asset.value), 0)).where(
            _active(user_id),
            Asset.side == "asset",
            Asset.counted.is_(True),
            Asset.currency == currency,
        )
    )
    return Decimal(total or 0).quantize(Decimal("0.01"))


async def soft_delete(session: AsyncSession, user_id: int, asset_id: int) -> Asset:
    row = await get_asset(session, user_id, asset_id)
    row.deleted_at = utcnow()
    return row
