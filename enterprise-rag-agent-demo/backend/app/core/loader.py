"""
文档解析模块 (Loader)。

职责：把 txt / md / pdf 三类原始文件统一成 [(page_no, text)] 列表。
- txt / md：当作单页文本，page_no=1
- pdf：按页解析，每页一个 (page_no, text)，便于回溯引用页码

企业级 RAG 链路里，loader 通常会扩展到：
- Office 三件套（docx / pptx / xlsx）
- HTML / Confluence / Notion 导出
- 飞书 / 钉钉 / 企业微信文档
- 数据库表 / 工单系统 (Jira / 客服系统)
这里聚焦最小闭环。
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass

from pypdf import PdfReader


@dataclass
class LoadedPage:
    page: int           # 从 1 开始
    text: str


def load_document(file_path: str) -> list[LoadedPage]:
    ext = os.path.splitext(file_path)[1].lower()
    if ext in (".txt", ".md", ".markdown"):
        return _load_text(file_path)
    if ext == ".pdf":
        return _load_pdf(file_path)
    raise ValueError(f"unsupported file type: {ext}")


def _load_text(file_path: str) -> list[LoadedPage]:
    with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
        text = f.read()
    return [LoadedPage(page=1, text=text)]


def _load_pdf(file_path: str) -> list[LoadedPage]:
    reader = PdfReader(file_path)
    pages: list[LoadedPage] = []
    for idx, page in enumerate(reader.pages, start=1):
        try:
            text = page.extract_text() or ""
        except Exception:
            text = ""
        text = normalize_pdf_text(text)
        if text.strip():
            pages.append(LoadedPage(page=idx, text=text))
    return pages


# CJK Unified Ideographs + 全角标点 + 假名（让中日韩混排也按 CJK 处理）
_CJK_RE = re.compile(
    r"[　-〿㐀-䶿一-鿿豈-﫿＀-￯゠-ヿ぀-ゟ]"
)


def _is_cjk(ch: str) -> bool:
    return bool(ch) and bool(_CJK_RE.match(ch))


def normalize_pdf_text(raw: str) -> str:
    """
    清洗 PDF（尤其是 Calibre 转出来的电子书）按"视觉行"硬切的文本。

    规则：
      1. 统一换行符；将连续 3+ 换行折叠成段落分隔（双换行）
      2. 去掉换行前的尾随空白
      3. 单换行（行内换行）的处理：
         - 两侧任一为 CJK 字符 → 直接拼接（中文不需要空格）
         - 两侧都是 ASCII 字母/数字 → 用单空格连接（保护英文单词不粘连）
         - 其它情况 → 用空格连接，保险
      4. 段落之间保留双换行，便于后续 chunker 按段落识别边界
      5. 折叠多余空格

    注意：这里不会跨页拼接，因为页面级在 _load_pdf 里就分开了。
    """
    if not raw:
        return ""

    text = raw.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+\n", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)

    # 用占位符暂存段落分隔，方便单换行做整体处理
    para_token = "\x00PARA\x00"
    text = text.replace("\n\n", para_token)

    out: list[str] = []
    for i, ch in enumerate(text):
        if ch != "\n":
            out.append(ch)
            continue
        prev = out[-1] if out else ""
        nxt = text[i + 1] if i + 1 < len(text) else ""
        if not prev or not nxt:
            continue
        if _is_cjk(prev) or _is_cjk(nxt):
            # 中文（或中英交界）直接拼接
            continue
        # 纯 ASCII 行末换行：留个空格防止单词粘在一起
        if out and out[-1] != " ":
            out.append(" ")
    text = "".join(out)

    text = text.replace(para_token, "\n\n")
    text = re.sub(r"[ \t]{2,}", " ", text)
    # 双换行内残留的空格清掉
    text = re.sub(r"\n[ \t]+", "\n", text)
    text = re.sub(r"[ \t]+\n", "\n", text)
    return text.strip()
