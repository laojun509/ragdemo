import { useState } from 'react'
import { askQuery } from '../api.js'

export default function ChatPanel({ user }) {
  const [query, setQuery] = useState('公司年假怎么计算？')
  const [topK, setTopK] = useState(5)
  const [loading, setLoading] = useState(false)
  const [resp, setResp] = useState(null)
  const [error, setError] = useState('')

  async function onAsk() {
    if (!query.trim()) return
    setLoading(true)
    setError('')
    try {
      const r = await askQuery(query, topK)
      setResp(r)
    } catch (e) {
      setError(String(e))
    } finally {
      setLoading(false)
    }
  }

  return (
    <div>
      <div className="card">
        <textarea
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="向知识库提问…"
        />
        <div className="row" style={{ marginTop: 8 }}>
          <span className="muted">top_k:</span>
          <input
            type="number"
            min={1}
            max={20}
            value={topK}
            onChange={(e) => setTopK(Number(e.target.value))}
            style={{ width: 70 }}
          />
          <button className="primary" disabled={loading} onClick={onAsk}>
            {loading ? '检索 + 生成中…' : '提问'}
          </button>
          <span className="muted">
            身份：{user.user_id} / {user.department} / L{user.permission_level}
          </span>
        </div>
      </div>

      {error && <div className="card"><span className="tag err">{error}</span></div>}

      {resp && (
        <div className="card">
          <div className="kpi">
            <div className="item">检索 {resp.retrieval_latency_ms.toFixed(0)} ms</div>
            <div className="item">LLM {resp.llm_latency_ms.toFixed(0)} ms</div>
            <div className="item">总 {resp.total_latency_ms.toFixed(0)} ms</div>
            <div className="item">命中 {resp.citations.length} 个 chunk</div>
          </div>
          <hr />
          <div className="answer">{resp.answer}</div>
          <hr />
          <div className="muted" style={{ marginBottom: 6 }}>引用</div>
          {resp.citations.map((c, i) => (
            <div className="citation" key={c.chunk_id}>
              <div className="meta">
                [{i + 1}] {c.source} · 第 {c.page ?? 1} 页 · score={c.score.toFixed(3)} · doc_id={c.doc_id.slice(0, 8)}…
              </div>
              <div>{c.snippet}</div>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
