"""
SQLite 元数据模型。

设计要点：
- Document:    一份原始文档，企业里通常对应一个文件 / 一个 wiki 页 / 一条工单
- QueryLog:    每一次问答的全链路日志，企业里要做可观测、审计
- EvalRecord:  离线评估记录，企业里 RAG 上线前必须有
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import JSON, DateTime, Float, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.database import Base


class Document(Base):
    __tablename__ = "documents"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)  # doc_id (uuid)
    filename: Mapped[str] = mapped_column(String(512))
    file_type: Mapped[str] = mapped_column(String(32))
    file_path: Mapped[str] = mapped_column(String(1024))

    # === 权限控制字段：企业级 RAG 的关键 ===
    department: Mapped[str] = mapped_column(String(64), default="public", index=True)
    permission_level: Mapped[int] = mapped_column(Integer, default=1, index=True)

    # === 切分后产生了多少 chunk，便于核对 ===
    num_chunks: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(32), default="ready")  # uploading / parsing / ready / failed
    error: Mapped[str | None] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class QueryLog(Base):
    __tablename__ = "query_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(String(64), index=True)
    user_department: Mapped[str] = mapped_column(String(64))
    user_permission_level: Mapped[int] = mapped_column(Integer, default=1)

    query: Mapped[str] = mapped_column(Text)
    answer: Mapped[str] = mapped_column(Text)

    # 召回的 chunk 摘要（doc_id / source / page / score / chunk_text 前 N 字）
    retrieved_chunks: Mapped[list] = mapped_column(JSON, default=list)

    # 关键性能指标：方便做监控
    retrieval_latency_ms: Mapped[float] = mapped_column(Float, default=0.0)
    llm_latency_ms: Mapped[float] = mapped_column(Float, default=0.0)
    total_latency_ms: Mapped[float] = mapped_column(Float, default=0.0)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)


class EvalRecord(Base):
    """
    离线评估记录。
    最常见的两个指标：
      - retrieval hit:   召回里是否包含 ground-truth 的 doc_id
      - answer hit:      生成答案是否包含期望关键词
    """
    __tablename__ = "eval_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[str] = mapped_column(String(64), index=True)

    question: Mapped[str] = mapped_column(Text)
    expected_doc_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    expected_keywords: Mapped[list] = mapped_column(JSON, default=list)

    retrieved_doc_ids: Mapped[list] = mapped_column(JSON, default=list)
    answer: Mapped[str] = mapped_column(Text, default="")

    retrieval_hit: Mapped[bool] = mapped_column(default=False)
    answer_hit: Mapped[bool] = mapped_column(default=False)
    latency_ms: Mapped[float] = mapped_column(Float, default=0.0)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
