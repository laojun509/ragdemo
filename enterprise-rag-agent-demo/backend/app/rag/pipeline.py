"""
RAG Pipeline 编排。

把单次问答的全链路收敛在一个函数里，方便：
- 上层（FastAPI / 评估器）只调一次
- 写日志 / 计算延迟 / 后续插 trace 都集中在这里

链路（核心 5 步）：
    Query
      → Retrieve (embed + 权限过滤 + 向量检索)
      → Build Context (按编号拼 Prompt)
      → LLM Generate
      → Pack Citations
      → 返回 + 由上层落 QueryLog
"""
from __future__ import annotations

import time
from dataclasses import dataclass

from app.config import get_settings
from app.rag import llm, prompt, retriever
from app.rag.vectorstore import StoredChunk


@dataclass
class RagResult:
    query: str
    answer: str
    chunks: list[tuple[StoredChunk, float]]
    retrieval_latency_ms: float
    llm_latency_ms: float
    total_latency_ms: float


def run_rag(
    query: str,
    department: str,
    permission_level: int,
    top_k: int | None = None,
) -> RagResult:
    s = get_settings()
    top_k = top_k or s.top_k

    t_total_start = time.perf_counter()

    # 1) 检索
    t_r0 = time.perf_counter()
    hits = retriever.retrieve(
        query=query,
        top_k=top_k,
        department=department,
        permission_level=permission_level,
    )
    retrieval_latency_ms = (time.perf_counter() - t_r0) * 1000

    chunks_only = [c for c, _ in hits]

    # 2) 拼 prompt + 调 LLM
    messages = prompt.build_messages(query, chunks_only)
    if not chunks_only:
        # 没召回到任何东西就不浪费 LLM 配额了
        answer = "根据现有资料无法回答（未检索到相关内容，可能没有权限或知识库未收录）。"
        llm_latency_ms = 0.0
    else:
        answer, llm_latency_ms = llm.chat(messages)

    total_latency_ms = (time.perf_counter() - t_total_start) * 1000

    return RagResult(
        query=query,
        answer=answer,
        chunks=hits,
        retrieval_latency_ms=retrieval_latency_ms,
        llm_latency_ms=llm_latency_ms,
        total_latency_ms=total_latency_ms,
    )
