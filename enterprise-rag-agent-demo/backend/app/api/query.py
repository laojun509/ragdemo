"""
问答 API：POST /query
执行 RAG 链路并落库（QueryLog）。
"""
from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.database import get_session
from app.db.models import QueryLog
from app.deps.auth import UserContext, get_current_user
from app.rag.pipeline import run_rag
from app.schemas.query import Citation, QueryRequest, QueryResponse


router = APIRouter()


@router.post("", response_model=QueryResponse)
async def query(
    payload: QueryRequest,
    user: UserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_session),
):
    result = run_rag(
        query=payload.query,
        department=user.department,
        permission_level=user.permission_level,
        top_k=payload.top_k,
    )

    citations = [
        Citation(
            chunk_id=c.chunk_id,
            doc_id=c.doc_id,
            source=c.source,
            page=c.page,
            score=score,
            snippet=c.text[:200],
        )
        for c, score in result.chunks
    ]

    log = QueryLog(
        user_id=user.user_id,
        user_department=user.department,
        user_permission_level=user.permission_level,
        query=result.query,
        answer=result.answer,
        retrieved_chunks=[ci.model_dump() for ci in citations],
        retrieval_latency_ms=result.retrieval_latency_ms,
        llm_latency_ms=result.llm_latency_ms,
        total_latency_ms=result.total_latency_ms,
        created_at=datetime.utcnow(),
    )
    db.add(log)
    await db.commit()

    return QueryResponse(
        query=result.query,
        answer=result.answer,
        citations=citations,
        retrieval_latency_ms=result.retrieval_latency_ms,
        llm_latency_ms=result.llm_latency_ms,
        total_latency_ms=result.total_latency_ms,
    )
