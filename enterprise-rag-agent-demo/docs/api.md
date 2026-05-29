# 接口文档

所有接口都在 `/api` 前缀下。请求需要带模拟身份头：

| Header                     | 含义                | 默认值       |
| -------------------------- | ------------------- | ------------ |
| `X-User-Id`                | 用户标识            | `anonymous`  |
| `X-User-Department`        | 部门                | `public`     |
| `X-User-Permission-Level`  | 权限等级（整数）    | `1`          |

权限规则：
- 用户只能看到 `department == 自己部门` 或 `department == "public"` 的文档
- 用户只能看到 `permission_level <= 自己等级` 的文档

---

## 1. 文档管理

### `POST /api/documents`
上传文档并完成入库（同步：解析 → chunk → embedding → Qdrant + SQLite 元数据）。

`multipart/form-data`：
| 字段                | 类型   | 说明                                           |
| ------------------- | ------ | ---------------------------------------------- |
| `file`              | file   | `.txt` / `.md` / `.pdf`                        |
| `department`        | str    | 该文档所属部门                                 |
| `permission_level`  | int    | 该文档权限等级（越高越敏感）                   |
| `chunking_strategy` | str    | `recursive`（默认）/ `paragraph` / `fixed`     |

返回：
```json
{ "doc_id": "uuid", "filename": "xxx.md", "num_chunks": 12, "status": "ready" }
```

### `GET /api/documents`
返回当前用户可见的文档列表。

### `DELETE /api/documents/{doc_id}`
删除文档；同时清理 Qdrant 向量、本地文件、SQLite 记录。

---

## 2. 问答

### `POST /api/query`
执行 RAG 链路并落 `query_logs`。

请求体：
```json
{ "query": "公司年假怎么计算？", "top_k": 5 }
```

返回：
```json
{
  "query": "公司年假怎么计算？",
  "answer": "…[1][2]",
  "citations": [
    {
      "chunk_id": "uuid",
      "doc_id": "uuid",
      "source": "hr_annual_leave.md",
      "page": 1,
      "score": 0.81,
      "snippet": "工龄满 1 年不满 5 年：10 天 …"
    }
  ],
  "retrieval_latency_ms": 120.4,
  "llm_latency_ms": 980.5,
  "total_latency_ms": 1110.7
}
```

---

## 3. 查询日志

### `GET /api/logs?limit=50`
返回最近 N 条问答日志（含 query / answer / 命中 chunk 摘要 / 各阶段延迟）。

---

## 4. 评估

### `GET /api/eval/sample`
返回 `data/eval_set.json` 中的样例 cases。

### `POST /api/eval/run`
传入 `EvalCase[]` 跑评估，返回 summary。

EvalCase：
```json
{
  "question": "…",
  "expected_doc_id": null,
  "expected_keywords": ["关键词1", "关键词2"],
  "department": "public",
  "permission_level": 1
}
```

返回：
```json
{
  "run_id": "uuid",
  "total": 4,
  "retrieval_hits": 3,
  "answer_hits": 2,
  "retrieval_hit_rate": 0.75,
  "answer_hit_rate": 0.5,
  "avg_latency_ms": 1500
}
```

### `GET /api/eval/runs?run_id=...`
返回该 run 下逐条 record。
