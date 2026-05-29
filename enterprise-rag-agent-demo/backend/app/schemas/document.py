from datetime import datetime
from pydantic import BaseModel


class DocumentOut(BaseModel):
    id: str
    filename: str
    file_type: str
    department: str
    permission_level: int
    num_chunks: int
    status: str
    error: str | None = None
    created_at: datetime

    class Config:
        from_attributes = True


class UploadResponse(BaseModel):
    doc_id: str
    filename: str
    num_chunks: int
    status: str
