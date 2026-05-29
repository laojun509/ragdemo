# Enterprise RAG Agent Demo

一个最小但可运行的**企业级 RAG**学习项目。重点不是炫技，而是把企业里真正会做的事情落到代码里：
**文档摄入 → 切分 → 向量化 → 入库（带权限元数据）→ 检索（带权限过滤）→ 拼 Prompt → 生成 → 引用 → 写日志 → 离线评估**。

技术栈：Python 3.11 + FastAPI + LangChain + Qdrant + SQLite + React/Vite，LLM 与 Embedding 都通过 **OpenAI 兼容协议**调用，可一键切到任意 provider（OpenAI、Azure OpenAI、Qwen、Moonshot、本地 vLLM/Ollama 等）。

---

## 目录结构

```
enterprise-rag-agent-demo/
├─ backend/
│  ├─ app/
│  │  ├─ main.py                 FastAPI 入口（lifespan 建表 + 建 collection）
│  │  ├─ config.py               全局配置（.env 注入）
│  │  ├─ deps/auth.py            模拟用户身份注入（X-User-* 头）
│  │  ├─ db/
│  │  │  ├─ database.py          SQLite 异步引擎
│  │  │  └─ models.py            Document / QueryLog / EvalRecord
│  │  ├─ schemas/                Pydantic schemas
│  │  ├─ core/
│  │  │  ├─ loader.py            txt / md / pdf 解析
│  │  │  ├─ chunker.py           三种切分策略
│  │  │  └─ embedder.py          OpenAI 兼容 Embedding API
│  │  ├─ rag/
│  │  │  ├─ vectorstore.py       Qdrant 封装（带权限 filter）
│  │  │  ├─ retriever.py         embed + 检索
│  │  │  ├─ prompt.py            编号化引用 Prompt
│  │  │  ├─ llm.py               OpenAI 兼容 chat
│  │  │  └─ pipeline.py          一次问答的链路编排
│  │  ├─ services/ingest.py      上传 → 入库的服务层
│  │  ├─ eval/runner.py          评估器（retrieval_hit / answer_hit）
│  │  └─ api/
│  │     ├─ documents.py         /api/documents
│  │     ├─ query.py             /api/query
│  │     ├─ logs.py              /api/logs
│  │     └─ eval.py              /api/eval/*
│  ├─ requirements.txt
│  └─ Dockerfile
├─ frontend/
│  ├─ src/
│  │  ├─ App.jsx                 标签页 + 用户身份切换
│  │  ├─ api.js                  fetch 封装（注入身份头）
│  │  └─ components/
│  │     ├─ ChatPanel.jsx        问答 + 引用展示
│  │     ├─ DocumentsPanel.jsx   上传 / 列表 / 删除
│  │     ├─ LogsPanel.jsx        查询日志
│  │     └─ EvalPanel.jsx        评估
│  ├─ index.html / vite.config.js / package.json
│  ├─ nginx.conf                 生产构建后由 nginx 反代到 backend
│  └─ Dockerfile
├─ data/
│  ├─ samples/                   示例知识文档（HR / 工程 / 财务）
│  └─ eval_set.json              示例评估集
├─ docs/
│  ├─ architecture.md            架构图 + 模块职责 + 关键链路点
│  └─ api.md                     接口文档
├─ docker-compose.yml
├─ .env.example
└─ README.md
```

---

## 一、企业级 RAG 链路（重点理解）

```
[文档]
  ├─ ① loader     解析成 (page, text)
  ├─ ② chunker    切分成 chunks（recursive / paragraph / fixed）
  ├─ ③ embedder   批量调用 Embedding API 求向量
  └─ ④ vectorstore.upsert
                  把 vector + payload(doc_id/chunk_id/source/page/dept/level) 写入 Qdrant
                  同时在 SQLite 登记 documents 元数据

[问答]
  ├─ ⑤ retriever  query → embed → Qdrant search
  │               核心：在 search 时就用 Filter 应用 (department, permission_level)
  │                     而不是先取 top_k 再过滤，否则可能整批被过滤光
  ├─ ⑥ prompt     用 [1][2]… 编号化把 chunk 拼进 system+user
  ├─ ⑦ llm        OpenAI 兼容 chat.completions
  ├─ ⑧ pipeline   打点各阶段延迟，组装 citations
  └─ ⑨ query_logs 落 SQLite，做可观测 / 审计 / 回流

[评估]
  ⑩ eval/runner   对 EvalCase[] 跑 RAG，统计：
                   - retrieval_hit：召回的 doc_id 是否包含期望文档
                   - answer_hit   ：answer 文本是否包含期望关键词
                   - 平均端到端延迟
                  评估记录写 eval_records 表，便于回看
```

详见 [`docs/architecture.md`](docs/architecture.md)。

---

## 二、本地启动

### 方式 A：Docker Compose（最省事）

```bash
cp .env.example .env       # 填入 LLM_API_KEY、EMBEDDING_API_KEY
docker compose up --build
```

服务起来后：
- 前端：http://localhost:5173
- 后端：http://localhost:8000  （Swagger UI: `/docs`）
- Qdrant：http://localhost:6333  （Web UI: `/dashboard`）

第一次进入"文档"页：把 `data/samples/` 下的三个 md 上传一遍，部门和权限按文件名提示选。
然后到"问答"页提问。

### 方式 B：本地分别启动（不用 Docker 全套，只用 Docker 跑 Qdrant）

```bash
# 1. Qdrant
docker run -d -p 6333:6333 -v qdrant_data:/qdrant/storage qdrant/qdrant:v1.11.3

# 2. backend
cd backend
python -m venv .venv && source .venv/bin/activate    # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp ../.env.example ../.env
export $(grep -v '^#' ../.env | xargs)                # Windows PowerShell 用 Set-Item env
uvicorn app.main:app --reload --port 8000

# 3. frontend
cd ../frontend
npm install
npm run dev
```

打开 http://localhost:5173。

---

## 三、模拟用户与权限

为了演示企业级 RAG 最关键的能力 —— **基于身份的检索权限隔离**，前端右上角可以切换：
- `user_id`
- `department`：`public` / `engineering` / `hr` / `finance`
- `permission_level`：L1 ~ L4

可见性规则（同时作用于"文档列表"和"检索召回"）：
```
( document.department == user.department  OR  document.department == "public" )
AND
( document.permission_level <= user.permission_level )
```

试一下：
1. 用 L4-finance 上传 `data/samples/finance_reimburse.md`，部门 finance，权限 L2
2. 切到 hr 部门 L1 提问"出差住宿报销多少？" → 应当**检索不到**
3. 切到 finance 部门 L2 提问 → 能正常回答并显示引用

---

## 四、企业级 RAG 工程链路要点（面试也用得上）

1. **元数据 SQL + 向量 Qdrant 分库**
   职责清晰：SQL 管"文档 / 用户 / 日志 / 评估"，向量库管 ANN。

2. **权限过滤要进 ANN 内部**
   把 `department`、`permission_level` 作为 Qdrant payload index，用 `Filter` 过滤后再算 top_k。

3. **chunk payload 是引用的源头**
   `source / page / chunk_id / doc_id` 必须随 chunk 一起入库，否则前端做不了引用展示。

4. **Prompt 中显式编号引用**
   ```
   [1] 来源：xxx.md（第 1 页）
   chunk text…

   [2] 来源：…
   ```
   并要求模型在答案末尾用 `[n]` 标注。

5. **每次问答都落 query_log**
   query / 召回 chunk / answer / 各阶段延迟 是日后做监控、回流、A/B 的基础。

6. **离线评估必须有**
   即使最简陋的 retrieval_hit + 关键词命中，也比"我感觉效果不错"靠谱百倍。

7. **可扩展点**
   Hybrid 检索 (BM25 + Vector) / Rerank / 多路召回 / HyDE / 流式输出 / Function Calling /
   异步 ingest 队列 / OpenTelemetry trace / Ragas 评估 / PII 脱敏 / Prompt injection 防护。
   每一项在生产里都很重要，本 demo 留好接口位但不实现。

---

## 五、接口速查

详见 [`docs/api.md`](docs/api.md)。

| Method | Path                       | 说明                         |
| ------ | -------------------------- | ---------------------------- |
| POST   | /api/documents             | 上传 + 入库                  |
| GET    | /api/documents             | 列表（按用户权限过滤）       |
| DELETE | /api/documents/{doc_id}    | 删除（同步清 Qdrant）        |
| POST   | /api/query                 | RAG 问答                     |
| GET    | /api/logs                  | 查询日志                     |
| GET    | /api/eval/sample           | 样例评估集                   |
| POST   | /api/eval/run              | 跑评估                       |
| GET    | /api/eval/runs?run_id=…    | 评估明细                     |

---

## 六、调参建议

| 维度 | 建议起点 | 备注 |
| ---- | -------- | ---- |
| `chunk_size` | 中文 400~600 字 | 段落较长用更大 |
| `chunk_overlap` | 50~100 字 | 段落跨界时减少信息丢失 |
| `top_k` | 5 | 加 rerank 后可降到 3 |
| `temperature` | 0.0~0.2 | 知识库问答低温度更稳 |
| `embedding_model` | `text-embedding-3-small` 起步 | 中文场景可换 `bge-m3`、`Qwen3-Embedding` 等 |

---

## 七、清理与重置

```bash
# 清空 SQLite + 上传文件
rm -rf data/app.db data/uploads/*

# 清空 Qdrant collection（任选其一）
curl -X DELETE http://localhost:6333/collections/rag_chunks
# 或 docker compose 下：
docker compose down -v   # 注意会一起清掉 Qdrant 数据卷
```

---

## License

MIT，仅用于学习交流。
