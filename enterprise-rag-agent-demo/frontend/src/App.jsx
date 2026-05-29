import { useEffect, useState } from 'react'
import { loadUser, saveUser } from './api.js'
import DocumentsPanel from './components/DocumentsPanel.jsx'
import ChatPanel from './components/ChatPanel.jsx'
import LogsPanel from './components/LogsPanel.jsx'
import EvalPanel from './components/EvalPanel.jsx'

const TABS = [
  { key: 'chat', label: '问答' },
  { key: 'docs', label: '文档' },
  { key: 'logs', label: '查询日志' },
  { key: 'eval', label: '评估' },
]

export default function App() {
  const [tab, setTab] = useState('chat')
  const [user, setUser] = useState(loadUser())

  useEffect(() => {
    saveUser(user)
  }, [user])

  return (
    <div className="container">
      <header>
        <h1>Enterprise RAG Demo</h1>
        <UserBar user={user} onChange={setUser} />
      </header>

      <div className="tabs">
        {TABS.map((t) => (
          <button
            key={t.key}
            className={tab === t.key ? 'active' : ''}
            onClick={() => setTab(t.key)}
          >
            {t.label}
          </button>
        ))}
      </div>

      {tab === 'chat' && <ChatPanel user={user} />}
      {tab === 'docs' && <DocumentsPanel user={user} />}
      {tab === 'logs' && <LogsPanel />}
      {tab === 'eval' && <EvalPanel />}
    </div>
  )
}

function UserBar({ user, onChange }) {
  return (
    <div className="row">
      <span className="muted">模拟用户：</span>
      <input
        value={user.user_id}
        onChange={(e) => onChange({ ...user, user_id: e.target.value })}
        style={{ width: 100 }}
      />
      <select
        value={user.department}
        onChange={(e) => onChange({ ...user, department: e.target.value })}
      >
        <option value="public">public</option>
        <option value="engineering">engineering</option>
        <option value="hr">hr</option>
        <option value="finance">finance</option>
      </select>
      <select
        value={user.permission_level}
        onChange={(e) => onChange({ ...user, permission_level: Number(e.target.value) })}
      >
        <option value={1}>L1（普通员工）</option>
        <option value={2}>L2（主管）</option>
        <option value={3}>L3（经理）</option>
        <option value={4}>L4（高管）</option>
      </select>
    </div>
  )
}
