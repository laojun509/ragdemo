"""
FastAPI 入口。

启动顺序：
1. 读 .env / 环境变量初始化 Settings
2. 建立 SQLite 表
3. 确保 Qdrant collection 存在（按 embedding_dim 创建）
4. 注册路由
"""
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import documents, eval as eval_router, logs, query
from app.config import get_settings
from app.db.database import init_db
from app.rag.vectorstore import ensure_collection


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    await init_db()
    ensure_collection()
    mode = "local-path" if settings.qdrant_path else f"service({settings.qdrant_url})"
    print(f"[startup] {settings.app_name} ready. Qdrant mode={mode} collection={settings.qdrant_collection}")
    print(f"[startup] LLM={settings.llm_model} @ {settings.llm_base_url}")
    print(f"[startup] Embedding={settings.embedding_model} dim={settings.embedding_dim} @ {settings.embedding_base_url}")
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title=settings.app_name, lifespan=lifespan)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(documents.router, prefix=f"{settings.api_prefix}/documents", tags=["documents"])
    app.include_router(query.router, prefix=f"{settings.api_prefix}/query", tags=["query"])
    app.include_router(logs.router, prefix=f"{settings.api_prefix}/logs", tags=["logs"])
    app.include_router(eval_router.router, prefix=f"{settings.api_prefix}/eval", tags=["eval"])

    @app.get("/health")
    async def health():
        return {"status": "ok"}

    return app


app = create_app()
