from datetime import datetime
from pydantic import BaseModel


class EvalCase(BaseModel):
    question: str
    expected_doc_id: str | None = None
    expected_keywords: list[str] = []
    department: str = "public"
    permission_level: int = 1


class EvalSummary(BaseModel):
    run_id: str
    total: int
    retrieval_hits: int
    answer_hits: int
    retrieval_hit_rate: float
    answer_hit_rate: float
    avg_latency_ms: float


class EvalRecordOut(BaseModel):
    id: int
    run_id: str
    question: str
    expected_doc_id: str | None = None
    expected_keywords: list
    retrieved_doc_ids: list
    answer: str
    retrieval_hit: bool
    answer_hit: bool
    latency_ms: float
    created_at: datetime

    class Config:
        from_attributes = True
