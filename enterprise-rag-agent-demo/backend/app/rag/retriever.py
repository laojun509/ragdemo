"""
检索器 (Retriever)。

职责：把 query 文本 → 向量 → 带权限过滤地查 Qdrant → 返回 (chunk, score) 列表。

为什么单独一层：
- 后续可能加 hybrid (BM25 + vector) / rerank / multi-query / HyDE
  这些都属于"检索增强"，留个独立模块以后再扩。
"""
from __future__ import annotations

from app.core.embedder import embed_query
from app.rag.vectorstore import StoredChunk, search


def retrieve(
    query: str,
    top_k: int,
    department: str,
    permission_level: int,
) -> list[tuple[StoredChunk, float]]:
    vec = embed_query(query)
    return search(vec, top_k=top_k, department=department, permission_level=permission_level)
