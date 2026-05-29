"""
评估 API：
  POST /eval/run    传入 cases，返回 summary + run_id
  GET  /eval/runs   按 run_id 查 records
  GET  /eval/sample 返回示例评估集（来自 data/eval_set.json）
"""
from __future__ import annotations

import json
import os

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.database import get_session
from app.db.models import EvalRecord
from app.eval.runner import run_eval
from app.schemas.eval import EvalCase, EvalRecordOut, EvalSummary


router = APIRouter()

EVAL_SET_PATH = os.environ.get("EVAL_SET_PATH", "./data/eval_set.json")


@router.get("/sample", response_model=list[EvalCase])
async def sample_cases():
    if not os.path.exists(EVAL_SET_PATH):
        return []
    with open(EVAL_SET_PATH, "r", encoding="utf-8") as f:
        raw = json.load(f)
    return [EvalCase(**c) for c in raw]


@router.post("/run", response_model=EvalSummary)
async def run(
    cases: list[EvalCase],
    db: AsyncSession = Depends(get_session),
):
    if not cases:
        raise HTTPException(status_code=400, detail="cases is empty")
    return await run_eval(db, cases)


@router.get("/runs", response_model=list[EvalRecordOut])
async def get_records(
    run_id: str = Query(...),
    db: AsyncSession = Depends(get_session),
):
    stmt = select(EvalRecord).where(EvalRecord.run_id == run_id).order_by(EvalRecord.id.asc())
    rows = (await db.execute(stmt)).scalars().all()
    return rows
