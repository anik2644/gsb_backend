# app/utils/pagination.py

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func


async def paginate(db: AsyncSession, stmt, page: int, per_page: int) -> dict:
    # Count total
    count_stmt = select(func.count()).select_from(stmt.subquery())
    total = (await db.execute(count_stmt)).scalar()

    # Fetch page
    result = await db.execute(
        stmt.offset((page - 1) * per_page).limit(per_page)
    )
    items = result.scalars().all()

    return {
        "total":    total,
        "page":     page,
        "per_page": per_page,
        "pages":    (total + per_page - 1) // per_page,
        "items":    items,
    }