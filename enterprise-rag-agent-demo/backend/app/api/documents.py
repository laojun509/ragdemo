"""
文档相关 API：
  POST   /documents          上传文件并完成 ingest（同步）
  GET    /documents          列表（按用户权限过滤）
  DELETE /documents/{id}     删除（同时清理 Qdrant 与本地文件）
"""
from __future__ import annotations

import os
import uuid

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.db.database import get_session
from app.db.models import Document
from app.deps.auth import UserContext, get_current_user
from app.rag import vectorstore
from app.schemas.document import DocumentOut, UploadResponse
from app.services.ingest import ingest_file


router = APIRouter()


@router.post("", response_model=UploadResponse)
async def upload_document(
    file: UploadFile = File(...),
    department: str = Form("public"),
    permission_level: int = Form(1),
    chunking_strategy: str = Form("recursive"),
    user: UserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_session),
):
    if file.filename is None:
        raise HTTPException(status_code=400, detail="missing filename")
    ext = os.path.splitext(file.filename)[1].lower()
    if ext not in (".txt", ".md", ".markdown", ".pdf"):
        raise HTTPException(status_code=400, detail=f"unsupported file type: {ext}")

    s = get_settings()
    os.makedirs(s.upload_dir, exist_ok=True)
    saved_name = f"{uuid.uuid4().hex}{ext}"
    saved_path = os.path.join(s.upload_dir, saved_name)
    with open(saved_path, "wb") as f:
        f.write(await file.read())

    doc = await ingest_file(
        db,
        saved_path=saved_path,
        filename=file.filename,
        department=department,
        permission_level=permission_level,
        chunking_strategy=chunking_strategy,
    )
    return UploadResponse(
        doc_id=doc.id,
        filename=doc.filename,
        num_chunks=doc.num_chunks,
        status=doc.status,
    )


@router.get("", response_model=list[DocumentOut])
async def list_documents(
    user: UserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_session),
):
    """
    列表也按用户权限过滤：用户只看得到 自己部门 / public、且等级不高于自己 的文档。
    """
    stmt = (
        select(Document)
        .where(Document.permission_level <= user.permission_level)
        .where(Document.department.in_([user.department, "public"]))
        .order_by(Document.created_at.desc())
    )
    rows = (await db.execute(stmt)).scalars().all()
    return rows


@router.delete("/{doc_id}")
async def delete_document(
    doc_id: str,
    user: UserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_session),
):
    doc = await db.get(Document, doc_id)
    if doc is None:
        raise HTTPException(status_code=404, detail="not found")
    # 简化：仅校验是否对该文档有读权限
    if not (
        doc.permission_level <= user.permission_level
        and doc.department in (user.department, "public")
    ):
        raise HTTPException(status_code=403, detail="forbidden")

    vectorstore.delete_by_doc(doc_id)
    if doc.file_path and os.path.exists(doc.file_path):
        try:
            os.remove(doc.file_path)
        except OSError:
            pass
    await db.delete(doc)
    await db.commit()
    return {"status": "deleted", "doc_id": doc_id}
