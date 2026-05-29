"""
RAG Prompt 模板。

设计原则：
- 明确告诉模型 "只能依据 Context 回答"；不能瞎编。
- 把每个 chunk 编号 [1] [2] …，让模型在答案中显式标注引用。
  这样前端就能解析 [n] → 高亮对应的 citation。
- 如果 Context 不足以回答，要求模型说 "我不知道"。
"""
from __future__ import annotations

from app.rag.vectorstore import StoredChunk


SYSTEM_PROMPT = (
    "你是一个企业内部知识库助手。请严格依据下面提供的【参考资料】回答用户问题。\n"
    "要求：\n"
    "1. 只使用参考资料中的内容作答。如果资料不足以回答，请明确回答：\"根据现有资料无法回答\"。\n"
    "2. 在每个论点后用 [n] 的形式标注引用编号，例如：xxx [1][2]。\n"
    "3. 答案保持简洁、条理清晰。"
)


def render_context(chunks: list[StoredChunk]) -> str:
    """把召回 chunk 渲染成带编号的参考资料块。"""
    blocks = []
    for i, c in enumerate(chunks, start=1):
        header = f"[{i}] 来源：{c.source}（第 {c.page} 页）"
        blocks.append(f"{header}\n{c.text}")
    return "\n\n".join(blocks)


def build_messages(query: str, chunks: list[StoredChunk]) -> list[dict]:
    context = render_context(chunks) if chunks else "（无相关资料）"
    user = f"【参考资料】\n{context}\n\n【用户问题】\n{query}"
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user},
    ]
