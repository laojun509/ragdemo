import { useEffect, useState } from 'react'
import { listLogs } from '../api.js'

export default function LogsPanel() {
  const [logs, setLogs] = useState([])

  async function refresh() {
    setLogs(await listLogs(100))
  }

  useEffect(() => {
    refresh()
  }, [])

  return (
    <div className="card">
      <div className="row" style={{ justifyContent: 'space-between', marginBottom: 10 }}>
        <strong>最近 100 条问答日志</strong>
        <button className="ghost" onClick={refresh}>刷新</button>
      </div>
      <table>
        <thead>
          <tr>
            <th>时间</th>
            <th>用户</th>
            <th>部门/权限</th>
            <th>问题</th>
            <th>命中</th>
            <th>检索 ms</th>
            <th>LLM ms</th>
            <th>总 ms</th>
          </tr>
        </thead>
        <tbody>
          {logs.map((l) => (
            <tr key={l.id}>
              <td className="muted">{new Date(l.created_at).toLocaleString()}</td>
              <td>{l.user_id}</td>
              <td>{l.user_department} · L{l.user_permission_level}</td>
              <td>{l.query}</td>
              <td>{(l.retrieved_chunks || []).length}</td>
              <td>{l.retrieval_latency_ms.toFixed(0)}</td>
              <td>{l.llm_latency_ms.toFixed(0)}</td>
              <td>{l.total_latency_ms.toFixed(0)}</td>
            </tr>
          ))}
          {logs.length === 0 && (
            <tr><td colSpan={8} className="muted">暂无日志</td></tr>
          )}
        </tbody>
      </table>
    </div>
  )
}
