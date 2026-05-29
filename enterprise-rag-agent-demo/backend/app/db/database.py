"""
SQLite 异步会话工厂。
SQLite 这里只承担 "结构化元数据" 的存储职责：
  - 文档登记（doc_id、文件名、所属部门、权限等级）
  - 查询日志（query / hits / answer / latency）
  - 评估记录
向量数据本体保存在 Qdrant，不在这里。
"""
from __future__ import annotations

import os
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from app.config import get_settings


class Base(DeclarativeBase):
    pass


settings = get_settings()

# 确保 sqlite 文件所在目录存在
db_path = settings.sqlite_url.replace("sqlite+aiosqlite:///", "")
os.makedirs(os.path.dirname(db_path) or ".", exist_ok=True)

engine = create_async_engine(settings.sqlite_url, echo=False, future=True)
AsyncSessionLocal = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


async def get_session() -> AsyncSession:
    """FastAPI Depends 用：每个请求一个会话。"""
    async with AsyncSessionLocal() as session:
        yield session


async def init_db() -> None:
    """启动时建表。生产应改用 Alembic。"""
    # 必须在建表前 import 一下 models，让 SQLAlchemy 注册到 Base.metadata
    from app.db import models  # noqa: F401

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
