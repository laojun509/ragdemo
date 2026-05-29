import { useEffect, useState } from 'react'
import { fetchSampleEvalCases, listEvalRecords, runEval } from '../api.js'

export default function EvalPanel() {
  const [cases, setCases] = useState([])
  const [summary, setSummary] = useState(null)
  const [records, setRecords] = useState([])
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    fetchSampleEvalCases().then(setCases).catch((e) => setError(String(e)))
  }, [])

  async function onRun() {
    if (!cases.length) return
    setLoading(true)
    setError('')
    setRecords([])
    try {
      const s = await runEval(cases)
      setSummary(s)
      const recs = await listEvalRecords(s.run_id)
      setRecords(recs)
    } catch (e) {
      setError(String(e))
    } finally {
      setLoading(false)
    }
  }

  return (
    <div>
      <div className="card">
        <div className="row" style={{ justifyContent: 'space-between' }}>
          <strong>样例评估集（{cases.length} 条，来自 data/eval_set.json）</strong>
          <button className="primary" disabled={loading || !cases.length} onClick={onRun}>
            {loading ? '评估中…' : '运行评估'}
          </button>
        </div>
        <textarea
          style={{ marginTop: 10, height: 160 }}
          value={JSON.stringify(cases, null, 2)}
          onChange={(e) => {
            try {
              setCases(JSON.parse(e.target.value))
            } catch {}
          }}
        />
        {error && <div className="tag err" style={{ marginTop: 8 }}>{error}</div>}
      </div>

      {summary && (
        <div className="card">
          <strong>本次结果</strong>
          <div className="kpi" style={{ marginTop: 8 }}>
            <div className="item">run_id: {summary.run_id.slice(0, 8)}…</div>
            <div className="item">total: {summary.total}</div>
            <div className="item">retrieval_hit_rate: {(summary.retrieval_hit_rate * 100).toFixed(1)}%</div>
            <div className="item">answer_hit_rate: {(summary.answer_hit_rate * 100).toFixed(1)}%</div>
            <div className="item">avg_latency: {summary.avg_latency_ms.toFixed(0)} ms</div>
          </div>
        </div>
      )}

      {records.length > 0 && (
        <div className="card">
          <table>
            <thead>
              <tr>
                <th>问题</th>
                <th>期望文档</th>
                <th>检索命中</th>
                <th>答案命中</th>
                <th>关键词</th>
                <th>延迟 ms</th>
              </tr>
            </thead>
            <tbody>
              {records.map((r) => (
                <tr key={r.id}>
                  <td>{r.question}</td>
                  <td className="muted">{r.expected_doc_id || '—'}</td>
                  <td>
                    <span className={`tag ${r.retrieval_hit ? 'ok' : 'err'}`}>
                      {r.retrieval_hit ? 'hit' : 'miss'}
                    </span>
                  </td>
                  <td>
                    <span className={`tag ${r.answer_hit ? 'ok' : 'err'}`}>
                      {r.answer_hit ? 'hit' : 'miss'}
                    </span>
                  </td>
                  <td className="muted">{(r.expected_keywords || []).join(', ')}</td>
                  <td>{r.latency_ms.toFixed(0)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}
