# 架构说明

## 整体链路

```
                ┌───────────────────────────────────────────────────────┐
                │                     React + Vite                      │
                │   ChatPanel · DocumentsPanel · LogsPanel · EvalPanel  │
                └────────────────────────┬──────────────────────────────┘
                                         │  fetch + 用户身份头
                                         ▼
                ┌───────────────────────────────────────────────────────┐
                │                       FastAPI                         │
                │   /api/documents  /api/query  /api/logs  /api/eval    │
                └────────┬─────────────────────┬──────────────────┬─────┘
        upload / ingest  │            ask │ query                 │ eval
                         ▼                ▼                       ▼
   ┌──────────────────────────────┐  ┌─────────────────────┐   ┌──────────────┐
   │ loader → chunker → embedder  │  │  retriever          │   │ runner       │
   │                              │  │  (embed + filter +  │   │ (跑测试集    │
   │ vectorstore.upsert           │  │   vector search)    │   │   计指标)    │
   └─────────────┬────────────────┘  └──────────┬──────────┘   └──────┬───────┘
                 │                              │                     │
                 ▼                              ▼                     ▼
   ┌─────────────────────────────────────────────────────────────────────────┐
   │  Qdrant (向量 + payload: doc_id/chunk_id/source/page/dept/permission)   │
   └─────────────────────────────────────────────────────────────────────────┘
                 │
                 ▼
   ┌─────────────────────────────────────────────────────────────────────────┐
   │  SQLite                                                                 │
   │   - documents      文档登记 + 部门 / 权限                               │
   │   - query_logs     完整问答可观测日志                                   │
   │   - eval_records   离线评估明细                                         │
   └─────────────────────────────────────────────────────────────────────────┘

   ┌────────────────┐                ┌──────────────────────┐
   │  LLM API       │ ◀── prompt ──  │  prompt builder      │
   │  (OpenAI 兼容) │                │  (system + ctx + Q)  │
   └────────────────┘                └──────────────────────┘
```

## 模块职责

| 路径 | 角色 | 职责 |
| ---- | ---- | ---- |
| `app/core/loader.py`     | 解析层    | 把 txt/md/pdf 读成 `[(page, text)]` |
| `app/core/chunker.py`    | 切分层    | 按段落 / 固定长度 / Recursive 三种策略生成 chunks |
| `app/core/embedder.py`   | 向量化    | 调 OpenAI 兼容 Embedding API，批量 |
| `app/rag/vectorstore.py` | 向量库    | Qdrant 封装：upsert / 权限 filter / search |
| `app/rag/retriever.py`   | 检索层    | embed + 权限过滤 + top_k |
| `app/rag/prompt.py`      | 提示词    | system + 编号化的 context + 用户问题 |
| `app/rag/llm.py`         | LLM       | OpenAI 兼容 chat.completions |
| `app/rag/pipeline.py`    | 编排层    | 把上面五步串成一次 RAG 调用，并打点延迟 |
| `app/services/ingest.py` | 摄入服务  | 上传 → 落地 → 解析 → chunk → embed → 入库 |
| `app/eval/runner.py`     | 评估器    | 跑测试集，统计 retrieval_hit / answer_hit |
| `app/db/models.py`       | 元数据    | Document / QueryLog / EvalRecord |
| `app/api/*.py`           | HTTP 层   | FastAPI 路由 |
| `app/deps/auth.py`       | 身份注入  | 从 Header 解析模拟用户上下文 |

## 企业级 RAG 的关键链路点

1. **结构化元数据 + 向量数据分库**
   - SQLite 管 "谁的文档 / 谁问了什么"，Qdrant 管 "向量怎么找"。
   - 元数据需要事务性 / 关联查询；向量需要 ANN。两者职责不同。

2. **权限过滤要发生在向量检索之内**
   - 错误做法：先向量检索 top_k，再过滤权限。容易把整个 top_k 都过滤光。
   - 正确做法：把 `department` / `permission_level` 作为 payload index，用 Qdrant Filter 在 ANN 时同时生效。

3. **chunk 必须带回引用元信息**
   - `source` / `page` / `chunk_id` / `doc_id` 都要写到 payload，
     才能在答案里展示引用、并把引用映射回原文档。

4. **Prompt 要显式编号引用**
   - 用 `[1] [2] …` 标注每个 chunk 的位置，并要求模型在答案里输出 `[n]`，
     前端可以解析这些标记做高亮。

5. **每次问答都要写日志**
   - `query / 命中 chunk / answer / 各阶段延迟` 是排障和优化的基础。
   - 后续可以用这些日志做 RLHF / 数据回流。

6. **离线评估是上线前提**
   - 无评估的 RAG 调优 = 玄学。
   - 最起码要有 retrieval hit rate（与 LLM 解耦的检索质量）+ answer hit rate（端到端）。
   - 之后可以叠加 LLM-as-Judge / Faithfulness / Context Precision。

## 后续可扩展方向

- **检索增强**：Hybrid（BM25 + 向量） / Rerank（bge-reranker / Cohere） / HyDE / multi-query
- **生成增强**：Function calling 工具路由（FAQ / 数据库查询 / 知识库 / web）
- **流式输出**：SSE / WebSocket 推 LLM token
- **入库优化**：异步队列（Celery / RQ）+ 状态机；大文件批处理
- **可观测**：OpenTelemetry trace；Prometheus 指标；LangSmith / Phoenix
- **评估**：Ragas / TruLens；人工标注回流；A/B 不同 chunk_size / top_k
- **安全**：审计日志、PII 脱敏、prompt injection 防护、内容过滤
