"""
Qdrant 向量库封装。

每个 chunk 在 Qdrant 中的 payload 设计：
{
  "doc_id":            str,   # 关联 SQLite documents.id
  "chunk_id":          str,   # 这个 chunk 的稳定唯一 id
  "source":            str,   # 文件名，便于引用展示
  "page":              int,
  "text":              str,   # chunk 文本（前端答题时直接展示片段）
  "department":        str,   # 权限字段：所属部门
  "permission_level":  int,   # 权限字段：等级越高越敏感
  "extra":             dict,  # 预留扩展字段
}

权限过滤：在 search 时通过 Qdrant Filter 直接过滤
    - department 必须是 "public" 或者用户所属部门
    - permission_level 必须 ≤ 用户等级
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass

from qdrant_client import QdrantClient
from qdrant_client.http import models as qm

from app.config import get_settings


@dataclass
class StoredChunk:
    chunk_id: str
    doc_id: str
    source: str
    page: int
    text: str
    department: str
    permission_level: int


_client: QdrantClient | None = None


def get_client() -> QdrantClient:
    global _client
    if _client is None:
        s = get_settings()
        if s.qdrant_path:
            # 本地嵌入模式：不需要单独跑 Qdrant 服务，向量数据落到本地目录
            import os
            os.makedirs(s.qdrant_path, exist_ok=True)
            _client = QdrantClient(path=s.qdrant_path)
        else:
            _client = QdrantClient(url=s.qdrant_url, api_key=s.qdrant_api_key)
    return _client


def ensure_collection() -> None:
    """启动时确保 collection 存在；若存在则校验维度一致。"""
    s = get_settings()
    client = get_client()
    existing = {c.name for c in client.get_collections().collections}
    if s.qdrant_collection in existing:
        # 已存在则校验向量维度，防止偷换 embedding 模型导致后续 upsert 失败
        info = client.get_collection(s.qdrant_collection)
        try:
            existing_dim = info.config.params.vectors.size  # type: ignore[attr-defined]
        except AttributeError:
            existing_dim = None
        if existing_dim and existing_dim != s.embedding_dim:
            raise RuntimeError(
                f"collection '{s.qdrant_collection}' 维度={existing_dim}，"
                f"但当前 EMBEDDING_DIM={s.embedding_dim}（模型 {s.embedding_model}）。\n"
                "解决方法：要么改回原 embedding 模型，要么删除该 collection 后重建：\n"
                "  本地嵌入模式：删除 ./data/qdrant 目录\n"
                "  服务模式：curl -X DELETE http://<qdrant>/collections/" + s.qdrant_collection
            )
        return
    client.create_collection(
        collection_name=s.qdrant_collection,
        vectors_config=qm.VectorParams(size=s.embedding_dim, distance=qm.Distance.COSINE),
    )
    # 给权限字段建索引，filter 性能更好
    for field in ("doc_id", "department"):
        try:
            client.create_payload_index(
                collection_name=s.qdrant_collection,
                field_name=field,
                field_schema=qm.PayloadSchemaType.KEYWORD,
            )
        except Exception:
            pass
    try:
        client.create_payload_index(
            collection_name=s.qdrant_collection,
            field_name="permission_level",
            field_schema=qm.PayloadSchemaType.INTEGER,
        )
    except Exception:
        pass


def upsert_chunks(chunks: list[StoredChunk], vectors: list[list[float]]) -> None:
    s = get_settings()
    client = get_client()
    points = [
        qm.PointStruct(
            id=c.chunk_id,
            vector=vectors[i],
            payload={
                "doc_id": c.doc_id,
                "chunk_id": c.chunk_id,
                "source": c.source,
                "page": c.page,
                "text": c.text,
                "department": c.department,
                "permission_level": c.permission_level,
            },
        )
        for i, c in enumerate(chunks)
    ]
    client.upsert(collection_name=s.qdrant_collection, points=points)


def delete_by_doc(doc_id: str) -> None:
    s = get_settings()
    client = get_client()
    client.delete(
        collection_name=s.qdrant_collection,
        points_selector=qm.FilterSelector(
            filter=qm.Filter(must=[qm.FieldCondition(key="doc_id", match=qm.MatchValue(value=doc_id))])
        ),
    )


def build_permission_filter(department: str, permission_level: int) -> qm.Filter:
    """
    可见性规则：
        ( document.department == user.department  OR  document.department == "public" )
      AND
        ( document.permission_level <= user.permission_level )
    """
    department_clause = qm.Filter(
        should=[
            qm.FieldCondition(key="department", match=qm.MatchValue(value=department)),
            qm.FieldCondition(key="department", match=qm.MatchValue(value="public")),
        ]
    )
    level_clause = qm.FieldCondition(
        key="permission_level",
        range=qm.Range(lte=permission_level),
    )
    return qm.Filter(must=[department_clause, level_clause])


def search(
    query_vector: list[float],
    top_k: int,
    department: str,
    permission_level: int,
) -> list[tuple[StoredChunk, float]]:
    s = get_settings()
    client = get_client()
    flt = build_permission_filter(department, permission_level)
    hits = client.search(
        collection_name=s.qdrant_collection,
        query_vector=query_vector,
        limit=top_k,
        query_filter=flt,
        with_payload=True,
    )
    out: list[tuple[StoredChunk, float]] = []
    for h in hits:
        p = h.payload or {}
        out.append(
            (
                StoredChunk(
                    chunk_id=p.get("chunk_id", str(h.id)),
                    doc_id=p.get("doc_id", ""),
                    source=p.get("source", ""),
                    page=int(p.get("page", 1)),
                    text=p.get("text", ""),
                    department=p.get("department", "public"),
                    permission_level=int(p.get("permission_level", 1)),
                ),
                float(h.score),
            )
        )
    return out


def new_chunk_id() -> str:
    """生成稳定唯一的 chunk_id（uuid4）。"""
    return str(uuid.uuid4())
