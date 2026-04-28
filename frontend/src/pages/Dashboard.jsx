import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api'

export default function Dashboard({ me }) {
  const [data, setData] = useState(null)
  const [error, setError] = useState('')

  useEffect(() => {
    api.dashboard().then(setData).catch((e) => setError(e.message))
  }, [])

  if (!me) {
    return (
      <div className="card">
        <h2>Please log in</h2>
        <p className="muted">You need to be authenticated to see your dashboard.</p>
        <Link to="/login" className="btn btn-primary">Go to login</Link>
      </div>
    )
  }

  if (error) return <div className="card error">{error}</div>
  if (!data) return <div className="card">Loading dashboard…</div>

  const created = new Date(data.created_at).toLocaleDateString()
  const recent = data.attempts || []

  // Score chart — sparkline of last attempts
  const scores = recent.slice().reverse().map((a) => a.trust_score ?? 0)
  const maxLen = Math.max(scores.length, 1)

  return (
    <div className="dashboard">
      <h2>Welcome, {data.username}</h2>
      <p className="muted">Account created {created} · Trained on {data.sample_count} typing samples</p>

      <div className="metrics">
        <Metric label="Avg dwell time" value={fmtMs(data.avg_dwell_ms)} sub="time you hold each key" />
        <Metric label="Avg flight time" value={fmtMs(data.avg_flight_ms)} sub="gap between keystrokes" />
        <Metric label="Typing speed" value={data.typing_speed_cps ? data.typing_speed_cps + ' cps' : '—'} sub="characters / second" />
        <Metric label="Login attempts" value={recent.length} sub="last 25 shown" />
      </div>

      <div className="card">
        <h3>Trust score history</h3>
        {scores.length === 0 ? (
          <p className="muted">No login attempts yet.</p>
        ) : (
          <Sparkline values={scores} />
        )}
      </div>

      <div className="card">
        <h3>Recent login attempts</h3>
        <table className="attempts">
          <thead>
            <tr>
              <th>Time</th>
              <th>Password</th>
              <th>Trust score</th>
              <th>Risk</th>
              <th>Result</th>
            </tr>
          </thead>
          <tbody>
            {recent.length === 0 && (
              <tr><td colSpan="5" className="muted">No attempts yet.</td></tr>
            )}
            {recent.map((a) => (
              <tr key={a.id}>
                <td>{new Date(a.created_at).toLocaleString()}</td>
                <td>{a.password_correct ? '✓' : '✗'}</td>
                <td>{a.trust_score?.toFixed(1) ?? '—'}</td>
                <td><RiskBadge level={a.risk_level} /></td>
                <td>{a.allowed ? 'Allowed' : 'Blocked'}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}

function Metric({ label, value, sub }) {
  return (
    <div className="metric">
      <div className="metric-label">{label}</div>
      <div className="metric-value">{value}</div>
      <div className="metric-sub">{sub}</div>
    </div>
  )
}

function RiskBadge({ level }) {
  if (!level) return <span className="badge badge-grey">—</span>
  const cls = level === 'GREEN' ? 'badge-green' : level === 'YELLOW' ? 'badge-yellow' : 'badge-red'
  return <span className={'badge ' + cls}>{level}</span>
}

function Sparkline({ values }) {
  const w = 600, h = 140, pad = 10
  const max = 100, min = 0
  const step = (w - 2 * pad) / Math.max(1, values.length - 1)
  const points = values.map((v, i) => {
    const x = pad + i * step
    const y = pad + (1 - (v - min) / (max - min)) * (h - 2 * pad)
    return `${x},${y}`
  }).join(' ')
  return (
    <svg width="100%" viewBox={`0 0 ${w} ${h}`} className="sparkline">
      <line x1={pad} y1={pad + 0.3 * (h - 2*pad)} x2={w - pad} y2={pad + 0.3 * (h - 2*pad)}
            stroke="#22c55e" strokeOpacity="0.3" strokeDasharray="4 4" />
      <line x1={pad} y1={pad + 0.6 * (h - 2*pad)} x2={w - pad} y2={pad + 0.6 * (h - 2*pad)}
            stroke="#f59e0b" strokeOpacity="0.3" strokeDasharray="4 4" />
      <polyline points={points} fill="none" stroke="#a78bfa" strokeWidth="2.5" />
      {values.map((v, i) => {
        const x = pad + i * step
        const y = pad + (1 - (v - min) / (max - min)) * (h - 2 * pad)
        const color = v >= 70 ? '#22c55e' : v >= 40 ? '#f59e0b' : '#ef4444'
        return <circle key={i} cx={x} cy={y} r="4" fill={color} />
      })}
    </svg>
  )
}

function fmtMs(v) {
  if (v == null) return '—'
  return v.toFixed(0) + ' ms'
}
