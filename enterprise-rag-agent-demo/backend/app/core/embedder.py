"""
Embedding 模块。

只依赖 OpenAI 兼容协议（OpenAI / Azure OpenAI / 通义千问 / vLLM / Ollama 都可），
所以可以靠改 .env 的 EMBEDDING_BASE_URL 切到任意 provider。

要点：
- 批量 embed 减少 RTT（这里默认每批 64）
- 失败时让上层决定重试策略，避免在底层阻塞太久
"""
from __future__ import annotations

from typing import Iterable

from openai import OpenAI

from app.config import get_settings


_client: OpenAI | None = None


def _get_client() -> OpenAI:
    global _client
    if _client is None:
        s = get_settings()
        # 用一个不读系统/环境代理的 httpx client，避免 Windows IE 代理把 localhost 请求劫持掉
        import httpx
        http_client = httpx.Client(trust_env=False, timeout=60.0)
        _client = OpenAI(api_key=s.embedding_api_key, base_url=s.embedding_base_url, http_client=http_client)
    return _client


def embed_texts(texts: Iterable[str], batch_size: int = 64) -> list[list[float]]:
    """对一批文本批量求 embedding，按输入顺序返回。"""
    s = get_settings()
    client = _get_client()
    items = list(texts)
    out: list[list[float]] = []
    for i in range(0, len(items), batch_size):
        batch = items[i : i + batch_size]
        # encoding_format="float" 显式禁用 OpenAI SDK 默认的 base64，
        # 兼容 Ollama 等不识别 base64 的兼容服务。
        resp = client.embeddings.create(model=s.embedding_model, input=batch, encoding_format="float")
        out.extend([d.embedding for d in resp.data])
    return out


def embed_query(text: str) -> list[float]:
    return embed_texts([text])[0]
