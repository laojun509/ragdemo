from datetime import datetime
from pydantic import BaseModel, Field


class QueryRequest(BaseModel):
    query: str = Field(..., min_length=1)
    top_k: int | None = None


class Citation(BaseModel):
    chunk_id: str
    doc_id: str
    source: str          # 文件名
    page: int | None = None
    score: float
    snippet: str         # 命中片段前 N 字，便于前端展示


class QueryResponse(BaseModel):
    query: str
    answer: str
    citations: list[Citation]
    retrieval_latency_ms: float
    llm_latency_ms: float
    total_latency_ms: float


class QueryLogOut(BaseModel):
    id: int
    user_id: str
    user_department: str
    query: str
    answer: str
    retrieved_chunks: list
    retrieval_latency_ms: float
    llm_latency_ms: float
    total_latency_ms: float
    created_at: datetime

    class Config:
        from_attributes = True
