import { useEffect, useState } from 'react'
import { deleteDocument, listDocuments, uploadDocument } from '../api.js'

export default function DocumentsPanel({ user }) {
  const [docs, setDocs] = useState([])
  const [loading, setLoading] = useState(false)
  const [file, setFile] = useState(null)
  const [department, setDepartment] = useState('public')
  const [permissionLevel, setPermissionLevel] = useState(1)
  const [chunkingStrategy, setChunkingStrategy] = useState('recursive')
  const [error, setError] = useState('')

  async function refresh() {
    try {
      setDocs(await listDocuments())
    } catch (e) {
      setError(String(e))
    }
  }

  useEffect(() => {
    refresh()
  }, [user.user_id, user.department, user.permission_level])

  async function onUpload() {
    if (!file) return
    setLoading(true)
    setError('')
    try {
      await uploadDocument(file, {
        department,
        permission_level: permissionLevel,
        chunking_strategy: chunkingStrategy,
      })
      setFile(null)
      await refresh()
    } catch (e) {
      setError(String(e))
    } finally {
      setLoading(false)
    }
  }

  async function onDelete(id) {
    if (!confirm('确认删除？')) return
    try {
      await deleteDocument(id)
      await refresh()
    } catch (e) {
      setError(String(e))
    }
  }

  return (
    <div>
      <div className="card">
        <div className="row">
          <input
            type="file"
            accept=".txt,.md,.markdown,.pdf"
            onChange={(e) => setFile(e.target.files?.[0] || null)}
          />
          <select value={department} onChange={(e) => setDepartment(e.target.value)}>
            <option value="public">public</option>
            <option value="engineering">engineering</option>
            <option value="hr">hr</option>
            <option value="finance">finance</option>
          </select>
          <select
            value={permissionLevel}
            onChange={(e) => setPermissionLevel(Number(e.target.value))}
          >
            <option value={1}>L1</option>
            <option value={2}>L2</option>
            <option value={3}>L3</option>
            <option value={4}>L4</option>
          </select>
          <select value={chunkingStrategy} onChange={(e) => setChunkingStrategy(e.target.value)}>
            <option value="recursive">recursive (默认)</option>
            <option value="paragraph">paragraph</option>
            <option value="fixed">fixed</option>
          </select>
          <button className="primary" disabled={!file || loading} onClick={onUpload}>
            {loading ? '上传中…' : '上传并入库'}
          </button>
        </div>
        <div className="muted" style={{ marginTop: 8 }}>
          上传文件会经过：解析 → chunking → embedding → 入 Qdrant + SQLite 元数据登记。
        </div>
        {error && <div className="tag err" style={{ marginTop: 8 }}>{error}</div>}
      </div>

      <div className="card">
        <table>
          <thead>
            <tr>
              <th>文件</th>
              <th>类型</th>
              <th>部门</th>
              <th>权限</th>
              <th>chunks</th>
              <th>状态</th>
              <th>创建时间</th>
              <th></th>
            </tr>
          </thead>
          <tbody>
            {docs.map((d) => (
              <tr key={d.id}>
                <td>{d.filename}</td>
                <td>{d.file_type}</td>
                <td><span className="tag">{d.department}</span></td>
                <td>L{d.permission_level}</td>
                <td>{d.num_chunks}</td>
                <td>
                  <span className={`tag ${d.status === 'ready' ? 'ok' : d.status === 'failed' ? 'err' : 'warn'}`}>
                    {d.status}
                  </span>
                  {d.error && <div className="muted">{d.error}</div>}
                </td>
                <td className="muted">{new Date(d.created_at).toLocaleString()}</td>
                <td>
                  <button className="ghost" onClick={() => onDelete(d.id)}>删除</button>
                </td>
              </tr>
            ))}
            {docs.length === 0 && (
              <tr><td colSpan={8} className="muted">暂无文档（或当前用户权限不足）</td></tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  )
}
