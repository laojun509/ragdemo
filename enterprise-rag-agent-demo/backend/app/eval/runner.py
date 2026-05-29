"""
离线评估 (Eval Runner)。

很多人做 RAG 一上来就调链路 + 调 prompt 调到天荒地老，但没有评估指标，
就根本不知道自己改的好坏。这里给最小可用的两个指标：

1. retrieval_hit:
   召回的 chunk 列表里是否包含 expected_doc_id（即"该问题应该被哪份文档回答"）。
   评估检索器质量，与 LLM 解耦。

2. answer_hit:
   生成的 answer 文本里是否同时包含所有 expected_keywords。
   关键词命中是最朴素的答案评估方式。
   生产里通常会再叠加 LLM-as-Judge / Faithfulness / Context Precision 等。
"""
from __future__ import annotations

import time
import uuid
from datetime import datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import EvalRecord
from app.rag.pipeline import run_rag
from app.schemas.eval import EvalCase, EvalSummary


async def run_eval(db: AsyncSession, cases: list[EvalCase]) -> EvalSummary:
    run_id = str(uuid.uuid4())
    total = len(cases)
    retrieval_hits = 0
    answer_hits = 0
    total_latency = 0.0

    for case in cases:
        t0 = time.perf_counter()
        result = run_rag(
            query=case.question,
            department=case.department,
            permission_level=case.permission_level,
        )
        latency_ms = (time.perf_counter() - t0) * 1000
        total_latency += latency_ms

        retrieved_doc_ids = list({c.doc_id for c, _ in result.chunks})
        retrieval_hit = (
            case.expected_doc_id is None
            or case.expected_doc_id in retrieved_doc_ids
        )

        answer_lower = result.answer.lower()
        answer_hit = all(kw.lower() in answer_lower for kw in case.expected_keywords) if case.expected_keywords else False

        retrieval_hits += int(retrieval_hit)
        answer_hits += int(answer_hit)

        record = EvalRecord(
            run_id=run_id,
            question=case.question,
            expected_doc_id=case.expected_doc_id,
            expected_keywords=case.expected_keywords,
            retrieved_doc_ids=retrieved_doc_ids,
            answer=result.answer,
            retrieval_hit=retrieval_hit,
            answer_hit=answer_hit,
            latency_ms=latency_ms,
            created_at=datetime.utcnow(),
        )
        db.add(record)

    await db.commit()

    return EvalSummary(
        run_id=run_id,
        total=total,
        retrieval_hits=retrieval_hits,
        answer_hits=answer_hits,
        retrieval_hit_rate=retrieval_hits / total if total else 0.0,
        answer_hit_rate=answer_hits / total if total else 0.0,
        avg_latency_ms=total_latency / total if total else 0.0,
    )
