"""
LLM 调用封装。

只依赖 OpenAI 兼容协议（chat.completions），切换 provider 改 .env 即可。
返回 answer 文本 + 用时（毫秒）。
"""
from __future__ import annotations

import time

from openai import OpenAI

from app.config import get_settings


_client: OpenAI | None = None


def _get_client() -> OpenAI:
    global _client
    if _client is None:
        s = get_settings()
        # 不读系统/环境代理，避免 Windows IE 代理劫持本地 Ollama 请求
        import httpx
        http_client = httpx.Client(trust_env=False, timeout=120.0)
        _client = OpenAI(api_key=s.llm_api_key, base_url=s.llm_base_url, http_client=http_client)
    return _client


def chat(messages: list[dict]) -> tuple[str, float]:
    """非流式调用，返回 (text, latency_ms)。"""
    s = get_settings()
    client = _get_client()
    t0 = time.perf_counter()
    resp = client.chat.completions.create(
        model=s.llm_model,
        messages=messages,
        temperature=s.llm_temperature,
        max_tokens=s.llm_max_tokens,
    )
    latency_ms = (time.perf_counter() - t0) * 1000
    return resp.choices[0].message.content or "", latency_ms
