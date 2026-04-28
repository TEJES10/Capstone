import { useState, useRef, useEffect } from 'react'
import { api } from '../api'
import { useBiometricCapture } from '../biometrics'

const REQUIRED_SAMPLES = 5

export default function Register({ onDone }) {
  const [step, setStep] = useState(1)  // 1 = account info, 2 = typing samples, 3 = done
  const [form, setForm] = useState({ username: '', email: '', password: '' })
  const [samples, setSamples] = useState([])
  const [currentText, setCurrentText] = useState('')
  const [error, setError] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const inputRef = useRef(null)

  const cap = useBiometricCapture()

  useEffect(() => {
    if (step === 2) {
      cap.reset()
      setCurrentText('')
      setTimeout(() => inputRef.current?.focus(), 50)
    }
  }, [step, samples.length])

  const validateStep1 = () => {
    if (form.username.length < 3) return 'Username must be at least 3 characters'
    if (!form.email.includes('@')) return 'Please enter a valid email'
    if (form.password.length < 6) return 'Password must be at least 6 characters'
    return ''
  }

  const handleStep1Submit = (e) => {
    e.preventDefault()
    const err = validateStep1()
    if (err) { setError(err); return }
    setError('')
    setStep(2)
  }

  const handleSampleSubmit = (e) => {
    e.preventDefault()
    if (currentText !== form.password) {
      setError('That doesn\'t match the password you set. Type it exactly.')
      return
    }
    const session = cap.buildSession(currentText)
    if (session.key_events.length < 6) {
      setError('Too few keystrokes captured — please type your password normally.')
      return
    }
    setError('')
    const next = [...samples, session]
    setSamples(next)
    if (next.length >= REQUIRED_SAMPLES) {
      submitAll(next)
    } else {
      setCurrentText('')
      cap.reset()
      setTimeout(() => inputRef.current?.focus(), 50)
    }
  }

  const submitAll = async (allSamples) => {
    setSubmitting(true)
    setError('')
    try {
      await api.register({ ...form, samples: allSamples })
      setStep(3)
      setTimeout(() => onDone && onDone(), 1800)
    } catch (err) {
      setError(err.message)
      // roll back the last sample so user can retry
      setSamples((s) => s.slice(0, -1))
    } finally {
      setSubmitting(false)
    }
  }

  // ----- Render -----

  if (step === 3) {
    return (
      <div className="card success-card">
        <div className="big-check">✓</div>
        <h2>Registered.</h2>
        <p>Your behavioural baseline has been trained on {samples.length} typing samples.</p>
        <p className="muted">Redirecting to login…</p>
      </div>
    )
  }

  if (step === 1) {
    return (
      <div className="card">
        <h2>Create your account</h2>
        <p className="muted">After this, you'll type a passphrase {REQUIRED_SAMPLES} times so we can learn your normal typing rhythm.</p>
        <form onSubmit={handleStep1Submit} className="form">
          <label>
            Username
            <input value={form.username} onChange={(e) => setForm({ ...form, username: e.target.value })}
                   autoComplete="username" />
          </label>
          <label>
            Email
            <input type="email" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })}
                   autoComplete="email" />
          </label>
          <label>
            Password
            <input type="password" value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })}
                   autoComplete="new-password" />
          </label>
          {error && <div className="error">{error}</div>}
          <button type="submit" className="btn btn-primary btn-lg">Continue →</button>
        </form>
      </div>
    )
  }

  // step 2 — typing samples
  const progress = (samples.length / REQUIRED_SAMPLES) * 100
  return (
    <div className="card">
      <h2>Train your behavioural baseline</h2>
      <p className="muted">
        Type your password <strong>{REQUIRED_SAMPLES} times</strong> so we can learn how <em>you</em> type it —
        rhythm, speed, pauses. We capture timing, never store the keys.
        <strong> Sample {samples.length + 1} of {REQUIRED_SAMPLES}.</strong>
      </p>

      <div className="progress">
        <div className="progress-bar" style={{ width: progress + '%' }} />
      </div>

      <div className="passphrase">
        <span className="passphrase-label">Re-type your password</span>
        <code>{'•'.repeat(form.password.length)} ({form.password.length} characters)</code>
      </div>

      <form onSubmit={handleSampleSubmit} className="form">
        <input
          ref={inputRef}
          type="password"
          className="big-input"
          value={currentText}
          onChange={(e) => setCurrentText(e.target.value)}
          onKeyDown={cap.onKeyDown}
          onKeyUp={cap.onKeyUp}
          placeholder="Type your password…"
          autoComplete="new-password"
          spellCheck={false}
          disabled={submitting}
        />
        {error && <div className="error">{error}</div>}
        <button type="submit" className="btn btn-primary" disabled={submitting}>
          {submitting ? 'Training your model…' : (samples.length + 1 < REQUIRED_SAMPLES ? 'Submit sample' : 'Submit final sample & train')}
        </button>
      </form>
    </div>
  )
}
