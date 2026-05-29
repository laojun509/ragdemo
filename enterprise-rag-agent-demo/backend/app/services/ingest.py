"""
文档摄入服务 (Ingestion)。

把上传文件 → 解析 → chunk → embedding → 入 Qdrant + 元数据落 SQLite
这一整套流程封装成一个函数，让 API 层只负责 IO。

流程：
1. 落地原始文件到 upload_dir
2. loader 解析 (LoadedPage[])
3. chunker 切分 (Chunk[])
4. 给每个 chunk 生成稳定 chunk_id（uuid4）
5. embedder 批量求向量
6. 写入 Qdrant
7. SQLite documents 表登记
"""
from __future__ import annotations

import os
import uuid
from datetime import datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.core import chunker, embedder, loader
from app.db.models import Document
from app.rag import vectorstore


async def ingest_file(
    db: AsyncSession,
    *,
    saved_path: str,
    filename: str,
    department: str,
    permission_level: int,
    chunking_strategy: str = "recursive",
) -> Document:
    """
    saved_path: 已经写到磁盘的文件绝对路径
    filename:   原始文件名（用于展示 / 引用）
    """
    s = get_settings()
    doc_id = str(uuid.uuid4())
    file_type = os.path.splitext(filename)[1].lower().lstrip(".")

    doc = Document(
        id=doc_id,
        filename=filename,
        file_type=file_type,
        file_path=saved_path,
        department=department,
        permission_level=permission_level,
        num_chunks=0,
        status="parsing",
        created_at=datetime.utcnow(),
    )
    db.add(doc)
    await db.commit()
    await db.refresh(doc)

    try:
        # 1. 解析
        pages = loader.load_document(saved_path)

        # 2. chunk
        chunks = chunker.chunk_pages(
            pages=pages,
            strategy=chunking_strategy,
            chunk_size=s.chunk_size,
            chunk_overlap=s.chunk_overlap,
        )
        if not chunks:
            doc.status = "failed"
            doc.error = "解析后没有可索引的文本"
            await db.commit()
            return doc

        # 3. embed
        texts = [c.text for c in chunks]
        vectors = embedder.embed_texts(texts)

        # 4. upsert 到 Qdrant
        stored = [
            vectorstore.StoredChunk(
                chunk_id=vectorstore.new_chunk_id(),
                doc_id=doc_id,
                source=filename,
                page=c.page,
                text=c.text,
                department=department,
                permission_level=permission_level,
            )
            for c in chunks
        ]
        vectorstore.upsert_chunks(stored, vectors)

        doc.num_chunks = len(stored)
        doc.status = "ready"
        await db.commit()
        await db.refresh(doc)
    except Exception as exc:
        doc.status = "failed"
        doc.error = f"{type(exc).__name__}: {exc}"
        await db.commit()
        # 失败时清理 Qdrant 中可能写入的部分
        try:
            vectorstore.delete_by_doc(doc_id)
        except Exception:
            pass
        raise

    return doc
