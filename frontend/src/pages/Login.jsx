import { useState, useRef, useEffect } from 'react'
import { api } from '../api'
import { useBiometricCapture } from '../biometrics'

export default function Login({ onSuccess }) {
  const [form, setForm] = useState({ username: '', password: '' })
  const [error, setError] = useState('')
  const [result, setResult] = useState(null)
  const [submitting, setSubmitting] = useState(false)
  const userRef = useRef(null)
  const cap = useBiometricCapture()

  useEffect(() => {
    cap.reset()
    setTimeout(() => userRef.current?.focus(), 50)
  }, [])

  const handleSubmit = async (e) => {
    e.preventDefault()
    if (!form.username || !form.password) {
      setError('Username and password are required')
      return
    }
    setSubmitting(true)
    setError('')
    try {
      const session = cap.buildSession(form.password)
      const res = await api.login({ ...form, session })
      setResult(res)
      if (res.allowed) {
        setTimeout(() => onSuccess && onSuccess(), 2200)
      }
    } catch (err) {
      setError(err.message)
      setResult(null)
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="card">
      <h2>Welcome back</h2>
      <p className="muted">Log in. We'll silently check that your typing rhythm matches your baseline.</p>

      <form onSubmit={handleSubmit} className="form">
        <label>
          Username
          <input
            ref={userRef}
            value={form.username}
            onChange={(e) => setForm({ ...form, username: e.target.value })}
            onKeyDown={cap.onKeyDown}
            onKeyUp={cap.onKeyUp}
            autoComplete="username"
            disabled={submitting}
          />
        </label>
        <label>
          Password
          <input
            type="password"
            value={form.password}
            onChange={(e) => setForm({ ...form, password: e.target.value })}
            onKeyDown={cap.onKeyDown}
            onKeyUp={cap.onKeyUp}
            autoComplete="current-password"
            disabled={submitting}
          />
        </label>
        {error && <div className="error">{error}</div>}
        <button type="submit" className="btn btn-primary btn-lg" disabled={submitting}>
          {submitting ? 'Verifying…' : 'Log in'}
        </button>
      </form>

      {result && <ScorePopup result={result} />}
    </div>
  )
}

function ScorePopup({ result }) {
  const { trust_score, risk_level, password_correct, allowed, message, feature_breakdown, decision_score } = result

  const colorClass = {
    GREEN: 'risk-green',
    YELLOW: 'risk-yellow',
    RED: 'risk-red',
  }[risk_level] || 'risk-red'

  const topDeviations = Object.entries(feature_breakdown || {})
    .filter(([_, v]) => v && typeof v.z_score === 'number')
    .sort((a, b) => Math.abs(b[1].z_score) - Math.abs(a[1].z_score))
    .slice(0, 4)

  return (
    <div className="score-popup-wrap">
      <div className={`score-popup ${colorClass}`}>
        <div className="score-row">
          <div className="score-meter">
            <CircularScore value={trust_score} />
          </div>
          <div className="score-info">
            <div className="score-tag">Behavioural Trust Score</div>
            <div className="score-risk">{risk_level}</div>
            <div className="score-password">
              {password_correct ? '✓ Password correct' : '✗ Password incorrect'}
            </div>
            <div className="score-allowed">
              {allowed ? '✓ Login allowed' : '✗ Login blocked'}
            </div>
          </div>
        </div>

        <p className="score-message">{message}</p>

        {topDeviations.length > 0 && (
          <details className="breakdown">
            <summary>Feature breakdown (top deviations from your baseline)</summary>
            <table>
              <thead>
                <tr><th>Feature</th><th>Observed</th><th>Baseline</th><th>z-score</th></tr>
              </thead>
              <tbody>
                {topDeviations.map(([k, v]) => (
                  <tr key={k}>
                    <td>{k}</td>
                    <td>{v.observed}</td>
                    <td>{v.baseline_mean}</td>
                    <td className={Math.abs(v.z_score) > 2 ? 'z-bad' : ''}>
                      {v.z_score > 0 ? '+' : ''}{v.z_score}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
            <div className="raw-decision">Raw isolation-forest decision score: {decision_score}</div>
          </details>
        )}
      </div>
    </div>
  )
}

function CircularScore({ value }) {
  const v = Math.max(0, Math.min(100, value))
  const r = 54
  const c = 2 * Math.PI * r
  const offset = c - (v / 100) * c

  let color = '#ef4444'
  if (v >= 70) color = '#22c55e'
  else if (v >= 40) color = '#f59e0b'

  return (
    <svg width="140" height="140" viewBox="0 0 140 140" className="circular">
      <circle cx="70" cy="70" r={r} fill="none" stroke="rgba(255,255,255,0.08)" strokeWidth="12" />
      <circle
        cx="70" cy="70" r={r}
        fill="none" stroke={color} strokeWidth="12" strokeLinecap="round"
        strokeDasharray={c} strokeDashoffset={offset}
        transform="rotate(-90 70 70)"
        style={{ transition: 'stroke-dashoffset 1.2s cubic-bezier(.4,0,.2,1)' }}
      />
      <text x="70" y="76" textAnchor="middle" fontSize="32" fontWeight="700" fill="#fff">
        {Math.round(v)}
      </text>
      <text x="70" y="98" textAnchor="middle" fontSize="11" fill="#9ca3af" letterSpacing="1.5">
        / 100
      </text>
    </svg>
  )
}
