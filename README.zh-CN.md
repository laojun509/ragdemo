# ragdemo · 一份就够的企业级 RAG 参考实现

[![Python](https://img.shields.io/badge/Python-3.11-3776ab?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/React-18-61dafb?logo=react&logoColor=white)](https://react.dev/)
[![Qdrant](https://img.shields.io/badge/Qdrant-1.11-dc382d)](https://qdrant.tech/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](./LICENSE)

> 一份**最小但形态接近生产**的 RAG 参考代码。不是又一个 hello world：权限过滤、引用编号、查询审计、离线评估都齐了。开箱**完全离线**跑（Ollama），改一行 `.env` 切到 OpenAI / Azure / 通义千问。

简体中文 · [English](./README.md)

---

## 为什么再写一份 RAG demo

大部分教程到 *"embed → search → 拼 prompt"* 就停了。但生产里真正难的点全在别处：

1. **权限过滤必须进 ANN，不是 ANN 之后** —— 否则用户看不到的 chunk 把 top-k 占光，召回直接归零
2. **引用功能要从第一天就把 `source/page/chunk_id` 写进 payload** —— 后期补只能整库重灌
3. **每一次问答都要可审计** —— 没有 query / 召回 chunk / 各阶段延迟，你既不能调试也不能合规
4. **离线评估不是可选项** —— "我感觉效果还行"不是指标

这个 repo 是**能完整覆盖以上四点的最小代码量**。

## 你能拿走什么

- **基于身份的向量检索** —— `(department, permission_level)` 直接作为 Qdrant payload filter 进 ANN 内部
- **编号化引用 Prompt** —— 模型答案里 `[1][3]` 直接对应到文件名和页码
- **多 Provider 通吃** —— OpenAI、Azure、Ollama、vLLM、通义、Moonshot、LocalAI 改 `.env` 即可
- **嵌入式 Qdrant 模式** —— 本地开发零外部依赖
- **离线 ingest CLI** —— 大文件 / 整本书绕过 HTTP 超时
- **内置评估** —— `retrieval_hit` + `answer_hit`，带 JSON eval set
- **完整审计** —— 每次问答全链路落 SQLite，含召回 chunk、各阶段延迟、用户身份

## 一分钟跑起来（完全本地）

```bash
git clone https://github.com/laojun509/ragdemo.git
cd ragdemo/enterprise-rag-agent-demo

# 1. 拉本地模型（一次性）
ollama pull qwen2.5:7b
ollama pull bge-m3

# 2. 配置
cp .env.example .env

# 3. 起服务
docker compose up --build
```

之后访问：
- 前端 → http://localhost:5173
- API 文档 → http://localhost:8000/docs
- Qdrant UI → http://localhost:6333/dashboard

> 没 GPU？`qwen2.5:3b` 在 16GB MacBook 上能跑。要用 OpenAI？改 `.env` 就行。

## 架构

```
                    ┌──────────────┐
   用户身份 ───────▶│ FastAPI      │──▶ retriever（embed → 带 RBAC filter 的 ANN）
   (X-User-* 头)    │  pipeline    │──▶ prompt（编号化引用 [1][2]…）
                    │              │──▶ LLM（OpenAI 兼容 chat）
                    └──────┬───────┘
                           │
                           ▼
              ┌──────────────────────────────┐
              │  SQLite: documents,          │   ◀── 元数据 + 审计 + 评估
              │           query_logs,        │
              │           eval_records       │
              ├──────────────────────────────┤
              │  Qdrant（嵌入式或服务模式）: │   ◀── 向量 + payload-indexed 权限
              │  payload = {doc_id, source,  │
              │             page, chunk_id,  │
              │             department,      │
              │             permission_level,│
              │             text}            │
              └──────────────────────────────┘
```

调用链：`api/query.py` → `rag/pipeline.py` → `rag/retriever.py` → `rag/vectorstore.py:search`（带 `Filter`）→ `rag/prompt.py` → `rag/llm.py` → 落 `QueryLog`。

## 权限过滤（最容易写错的地方）

大多数"企业级 RAG 教程"在这一步就跑偏了：

```python
# enterprise-rag-agent-demo/backend/app/rag/vectorstore.py
def build_permission_filter(department: str, permission_level: int) -> qm.Filter:
    department_clause = qm.Filter(should=[
        qm.FieldCondition(key="department", match=qm.MatchValue(value=department)),
        qm.FieldCondition(key="department", match=qm.MatchValue(value="public")),
    ])
    level_clause = qm.FieldCondition(
        key="permission_level", range=qm.Range(lte=permission_level),
    )
    return qm.Filter(must=[department_clause, level_clause])
```

这个 filter 作为 `query_filter` 传进 `client.search(...)`，让 Qdrant 在算 ANN 的时候就排除掉用户无权读取的 chunk。**事后过滤会悄悄把召回率压低甚至归零。**

## 技术栈

| 层 | 选型 | 备注 |
| --- | --- | --- |
| 后端 | FastAPI + Uvicorn | 异步路由、lifespan 启动钩子、自带 Swagger |
| 数据校验 | Pydantic 2 + pydantic-settings | `.env` → `Settings` 单例 |
| 元数据库 | SQLite + SQLAlchemy 2.0 异步 + aiosqlite | Documents / QueryLog / EvalRecord |
| 向量库 | Qdrant 1.11（嵌入式 / 服务两种模式） | payload 索引上做 RBAC filter |
| 文档解析 | `pypdf` + 自写 `normalize_pdf_text` | 修复 Calibre 风格 PDF 的视觉换行 |
| 切分 | LangChain `RecursiveCharacterTextSplitter` | 中文友好分隔符 |
| Embedding | OpenAI 兼容（默认 Ollama `bge-m3`） | 改 `.env` 切 provider |
| LLM | OpenAI 兼容 chat（默认 Ollama `qwen2.5:7b`） | 同上 |
| 前端 | React 18 + Vite 5 | 不用状态管理库 / UI kit，故意保持瘦 |
| 部署 | Docker Compose | 一行起本地，Dockerfile 直接用于生产 |

## 目录结构

```
enterprise-rag-agent-demo/
├─ backend/
│  └─ app/
│     ├─ main.py                FastAPI lifespan + 建表/建 collection
│     ├─ config.py              .env → Settings
│     ├─ deps/auth.py           X-User-* 头 → UserContext
│     ├─ db/                    模型 + 异步引擎
│     ├─ core/
│     │  ├─ loader.py           txt/md/pdf + Calibre PDF 文本归一化
│     │  ├─ chunker.py          recursive / paragraph / fixed
│     │  └─ embedder.py         批量 OpenAI 兼容 embedding
│     ├─ rag/
│     │  ├─ vectorstore.py      Qdrant 封装 + RBAC filter
│     │  ├─ retriever.py        query → embed → search
│     │  ├─ prompt.py           编号化引用 prompt
│     │  ├─ llm.py              OpenAI 兼容 chat
│     │  └─ pipeline.py         端到端 RAG，已打点
│     ├─ services/ingest.py     上传→入库的服务层
│     ├─ scripts/ingest_book.py 大文件离线 ingest CLI
│     ├─ eval/runner.py         retrieval_hit + answer_hit
│     └─ api/                   /documents /query /logs /eval
├─ frontend/                    React + Vite UI
├─ data/                        示例文档 + 评估集
├─ docs/                        architecture.md + api.md
└─ docker-compose.yml
```

## 灌一整本书

长 PDF 走 HTTP 上传一定超时。用离线 CLI：

```bash
# 嵌入式 Qdrant 单进程独占，先停 backend
docker compose stop backend

backend/.venv/Scripts/python.exe \
  backend/app/scripts/ingest_book.py \
  "/path/to/your-book.pdf" \
  --department public --permission-level 1 \
  --chunk-size 700 --chunk-overlap 100 --batch-size 16

docker compose start backend
```

脚本带每批进度和 ETA。本地 Ollama + `bge-m3`，一本 290 页的中文书（约 14 万字）端到端**约 25 秒**搞定。

## 切换 Provider

要用 OpenAI？改 `.env`：

```diff
- LLM_BASE_URL=http://localhost:11434/v1
- LLM_API_KEY=ollama
- LLM_MODEL=qwen2.5:7b
+ LLM_BASE_URL=https://api.openai.com/v1
+ LLM_API_KEY=sk-...
+ LLM_MODEL=gpt-4o-mini
```

Azure OpenAI、阿里云通义 DashScope、Moonshot、vLLM、LocalAI —— 同样的方式，只要它们说 OpenAI 协议就行。

## 接口速查

| Method | Path | 说明 |
| --- | --- | --- |
| `POST` | `/api/documents` | 上传 + 入库 |
| `GET` | `/api/documents` | 列表（按用户权限过滤） |
| `DELETE` | `/api/documents/{id}` | 删除（同步清 Qdrant） |
| `POST` | `/api/query` | RAG 问答 |
| `GET` | `/api/logs` | 审计日志 |
| `GET` | `/api/eval/sample` | 自带评估集 |
| `POST` | `/api/eval/run` | 跑评估 |

用户身份通过请求头注入：`X-User-Id`, `X-User-Department`, `X-User-Permission-Level`。生产环境把这个 dependency 替换成 OIDC / JWT 即可。

## Roadmap

- [ ] 流式输出（SSE）—— 呼声最高的下一项
- [ ] Hybrid 检索（BM25 + 向量 + RRF）
- [ ] Cross-encoder rerank
- [ ] 异步 ingest 队列（Celery / RQ）+ 进度轮询
- [ ] OpenTelemetry trace
- [ ] Ragas 评估接入
- [ ] PII 脱敏 & Prompt injection 防护

欢迎给上面任何一项发 PR。每个都是独立模块 —— `docs/architecture.md` 标了所有切口位置。

## 参与贡献

欢迎 issue 和 PR。代码刻意保持精简，所以加功能的 diff 也会很小：
1. 除了 typo / 微调外，先开 issue 讨论再写
2. 新模块放在 `core/` 或 `rag/` 下，别让 `pipeline.py` 膨胀
3. 改了检索行为请跑一下 `POST /api/eval/run`，把 summary 贴进 PR

## Star 历史

如果这个项目帮你省了时间，给个 star 让更多人能看到。

[![Star History Chart](https://api.star-history.com/svg?repos=laojun509/ragdemo&type=Date)](https://star-history.com/#laojun509/ragdemo&Date)

## License

[MIT](./LICENSE) —— 商用、fork、二次发布都可以，回链不强求。
