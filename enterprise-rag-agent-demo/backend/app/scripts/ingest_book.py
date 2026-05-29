"""
CLI ingestion tool —— 离线把大文件（整本书 / 几百页 PDF）灌进知识库。

为什么需要它：
  HTTP 上传是同步的，整本书 embedding 要十几分钟，浏览器和 nginx 早就超时了。
  这里复用 loader / chunker / embedder / vectorstore 同一套实现，绕过 HTTP。

注意：
  本地嵌入式 Qdrant（QDRANT_PATH=./data/qdrant）是单进程独占的。
  跑这个脚本前请先把 backend (uvicorn) 停掉，跑完再起回来。

用法（项目根目录执行）：
  backend/.venv/Scripts/python.exe backend/app/scripts/ingest_book.py \
      "D:/ragdemo/某本书.pdf" \
      --department public --permission-level 1 \
      --chunk-size 700 --chunk-overlap 100 --batch-size 16
"""
from __future__ import annotations

import argparse
import asyncio
import os
import sys
import time
import uuid
from datetime import datetime

# 让 Windows 控制台正确输出中文
try:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass

# 允许直接 `python xxx.py` 运行（自动把 backend/ 加到 sys.path）
_HERE = os.path.dirname(os.path.abspath(__file__))
_BACKEND = os.path.abspath(os.path.join(_HERE, "..", ".."))
if _BACKEND not in sys.path:
    sys.path.insert(0, _BACKEND)

from app.config import get_settings  # noqa: E402
from app.core import chunker, embedder, loader  # noqa: E402
from app.db.database import AsyncSessionLocal, init_db  # noqa: E402
from app.db.models import Document  # noqa: E402
from app.rag import vectorstore  # noqa: E402


async def ingest(
    *,
    path: str,
    department: str,
    permission_level: int,
    strategy: str,
    chunk_size: int | None,
    chunk_overlap: int | None,
    batch_size: int,
) -> None:
    if not os.path.isfile(path):
        print(f"[error] file not found: {path}", file=sys.stderr)
        sys.exit(2)

    s = get_settings()
    cs = chunk_size if chunk_size is not None else s.chunk_size
    co = chunk_overlap if chunk_overlap is not None else s.chunk_overlap

    print(f"[init] sqlite = {s.sqlite_url}")
    if s.qdrant_path:
        print(f"[init] qdrant = path:{s.qdrant_path}  (单进程独占，确保 backend 已停)")
    else:
        print(f"[init] qdrant = url:{s.qdrant_url}")
    print(f"[init] embedding = {s.embedding_model} dim={s.embedding_dim} @ {s.embedding_base_url}")
    print(f"[init] chunk = strategy={strategy} size={cs} overlap={co}")

    await init_db()
    try:
        vectorstore.ensure_collection()
    except RuntimeError as exc:
        # 维度不一致这种致命问题让用户看到原文
        print(f"[error] {exc}", file=sys.stderr)
        sys.exit(4)

    t0 = time.time()
    print(f"[load] {path}")
    pages = loader.load_document(path)
    if not pages:
        print("[error] no extractable text — 是不是扫描版 PDF？需要 OCR", file=sys.stderr)
        sys.exit(3)
    total_chars = sum(len(p.text) for p in pages)
    print(f"[load] {len(pages)} pages with text, {total_chars} chars total")

    chunks = chunker.chunk_pages(
        pages=pages, strategy=strategy, chunk_size=cs, chunk_overlap=co
    )
    if not chunks:
        print("[error] no chunks produced", file=sys.stderr)
        sys.exit(3)
    print(f"[chunk] -> {len(chunks)} chunks")

    # 分批 embed，给点进度反馈，避免一口气阻塞十几分钟无声音
    texts = [c.text for c in chunks]
    n = len(texts)
    vectors: list[list[float]] = []
    embed_t0 = time.time()
    for i in range(0, n, batch_size):
        batch = texts[i : i + batch_size]
        bt = time.time()
        # embedder 内部会再分批，这里直接传 batch_size 让它一次过
        vs = embedder.embed_texts(batch, batch_size=batch_size)
        vectors.extend(vs)
        done = min(i + batch_size, n)
        avg = (time.time() - embed_t0) / max(done, 1)
        eta = avg * (n - done)
        print(
            f"[embed] {done}/{n}  batch={len(batch)} dt={time.time() - bt:.1f}s  eta~{eta/60:.1f}min",
            flush=True,
        )

    doc_id = str(uuid.uuid4())
    filename = os.path.basename(path)
    file_type = os.path.splitext(filename)[1].lower().lstrip(".")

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
    print(f"[upsert] {len(stored)} chunks -> qdrant")
    vectorstore.upsert_chunks(stored, vectors)

    async with AsyncSessionLocal() as db:
        doc = Document(
            id=doc_id,
            filename=filename,
            file_type=file_type,
            file_path=os.path.abspath(path),
            department=department,
            permission_level=permission_level,
            num_chunks=len(stored),
            status="ready",
            created_at=datetime.utcnow(),
        )
        db.add(doc)
        await db.commit()

    print(
        f"[done] doc_id={doc_id} chunks={len(stored)} "
        f"elapsed={time.time() - t0:.1f}s "
        f"(load+chunk={embed_t0 - t0:.1f}s embed={time.time() - embed_t0:.1f}s)"
    )


def main() -> None:
    ap = argparse.ArgumentParser(description="Offline ingest a single document into the RAG knowledge base.")
    ap.add_argument("file", help="path to .pdf / .md / .txt")
    ap.add_argument("--department", default="public", help="所属部门，默认 public")
    ap.add_argument("--permission-level", type=int, default=1, help="权限等级（越大越敏感），默认 1")
    ap.add_argument(
        "--strategy",
        default="recursive",
        choices=["recursive", "paragraph", "fixed"],
        help="切分策略，默认 recursive",
    )
    ap.add_argument("--chunk-size", type=int, default=None, help="覆盖 .env 里的 CHUNK_SIZE")
    ap.add_argument("--chunk-overlap", type=int, default=None, help="覆盖 .env 里的 CHUNK_OVERLAP")
    ap.add_argument("--batch-size", type=int, default=16, help="embedding 单批大小，默认 16")
    args = ap.parse_args()

    asyncio.run(
        ingest(
            path=args.file,
            department=args.department,
            permission_level=args.permission_level,
            strategy=args.strategy,
            chunk_size=args.chunk_size,
            chunk_overlap=args.chunk_overlap,
            batch_size=args.batch_size,
        )
    )


if __name__ == "__main__":
    main()
