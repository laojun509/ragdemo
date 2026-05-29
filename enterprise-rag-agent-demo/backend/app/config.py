"""
全局配置。所有需要从环境变量注入的参数集中在这里，
方便在 docker-compose / .env 中切换不同的 LLM / Embedding / 向量库后端。
"""
from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # ===== App =====
    app_name: str = "enterprise-rag-agent-demo"
    api_prefix: str = "/api"

    # ===== Storage =====
    # SQLite 用于存储元数据（文档登记、查询日志、评估记录）
    sqlite_url: str = "sqlite+aiosqlite:///./data/app.db"
    # 上传文件落地目录
    upload_dir: str = "./data/uploads"

    # ===== Vector store (Qdrant) =====
    # 两种模式二选一：
    #   - 服务模式：设置 qdrant_url（生产 / Docker compose 推荐）
    #   - 本地嵌入模式：设置 qdrant_path（不需要单独跑 Qdrant 服务），qdrant_url 留空
    qdrant_url: str | None = "http://localhost:6333"
    qdrant_path: str | None = None  # e.g. "./data/qdrant"
    qdrant_api_key: str | None = None
    qdrant_collection: str = "rag_chunks"

    # ===== Embedding =====
    # 兼容 OpenAI 协议的 Embedding 服务（OpenAI / Azure / 自建 vLLM / Ollama 等）
    embedding_base_url: str = "https://api.openai.com/v1"
    embedding_api_key: str = "sk-replace-me"
    embedding_model: str = "text-embedding-3-small"
    embedding_dim: int = 1536  # 与 embedding_model 必须一致

    # ===== LLM =====
    llm_base_url: str = "https://api.openai.com/v1"
    llm_api_key: str = "sk-replace-me"
    llm_model: str = "gpt-4o-mini"
    llm_temperature: float = 0.1
    llm_max_tokens: int = 1024

    # ===== Chunking 默认值 =====
    chunk_size: int = 500
    chunk_overlap: int = 80

    # ===== Retrieval =====
    top_k: int = 5

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")


@lru_cache
def get_settings() -> Settings:
    return Settings()
