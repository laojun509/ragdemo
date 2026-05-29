"""
查询日志 API：GET /logs
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.database import get_session
from app.db.models import QueryLog
from app.schemas.query import QueryLogOut


router = APIRouter()


@router.get("", response_model=list[QueryLogOut])
async def list_logs(
    limit: int = Query(50, ge=1, le=500),
    db: AsyncSession = Depends(get_session),
):
    stmt = select(QueryLog).order_by(QueryLog.id.desc()).limit(limit)
    rows = (await db.execute(stmt)).scalars().all()
    return rows
