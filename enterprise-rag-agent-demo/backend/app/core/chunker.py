"""
分块模块 (Chunker)。

提供三种切分策略：
1. paragraph    按空行/段落切，再合并到目标长度
2. fixed        固定长度切（按字符数），无 overlap
3. recursive    LangChain RecursiveCharacterTextSplitter，带 overlap，最常用

为什么要分块：
- LLM 上下文窗口有限
- 嵌入模型对超长文本的语义编码会被稀释
- 检索粒度过粗会把不相关内容也召回

经验值：中文 chunk_size 300~600 字、overlap 50~100 字效果较稳。
"""
from __future__ import annotations

from dataclasses import dataclass

from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.core.loader import LoadedPage


@dataclass
class Chunk:
    text: str
    page: int            # 来源页码，PDF 之外都是 1


def chunk_pages(
    pages: list[LoadedPage],
    strategy: str = "recursive",
    chunk_size: int = 500,
    chunk_overlap: int = 80,
) -> list[Chunk]:
    if strategy == "paragraph":
        return _chunk_paragraph(pages, chunk_size)
    if strategy == "fixed":
        return _chunk_fixed(pages, chunk_size)
    return _chunk_recursive(pages, chunk_size, chunk_overlap)


def _chunk_recursive(pages: list[LoadedPage], chunk_size: int, chunk_overlap: int) -> list[Chunk]:
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        # 中文友好的分隔符顺序
        separators=["\n\n", "\n", "。", "！", "？", "；", ".", "!", "?", ";", " ", ""],
    )
    chunks: list[Chunk] = []
    for page in pages:
        for piece in splitter.split_text(page.text):
            if piece.strip():
                chunks.append(Chunk(text=piece, page=page.page))
    return chunks


def _chunk_fixed(pages: list[LoadedPage], chunk_size: int) -> list[Chunk]:
    chunks: list[Chunk] = []
    for page in pages:
        text = page.text
        for i in range(0, len(text), chunk_size):
            piece = text[i : i + chunk_size]
            if piece.strip():
                chunks.append(Chunk(text=piece, page=page.page))
    return chunks


def _chunk_paragraph(pages: list[LoadedPage], chunk_size: int) -> list[Chunk]:
    chunks: list[Chunk] = []
    for page in pages:
        buf = ""
        for para in page.text.split("\n\n"):
            para = para.strip()
            if not para:
                continue
            if len(buf) + len(para) + 1 <= chunk_size:
                buf = f"{buf}\n{para}" if buf else para
            else:
                if buf:
                    chunks.append(Chunk(text=buf, page=page.page))
                buf = para
        if buf:
            chunks.append(Chunk(text=buf, page=page.page))
    return chunks
