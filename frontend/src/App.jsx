import { Routes, Route, Link, useNavigate, useLocation } from 'react-router-dom'
import { useEffect, useState } from 'react'
import { api } from './api'

import Welcome from './pages/Welcome.jsx'
import Register from './pages/Register.jsx'
import Login from './pages/Login.jsx'
import Dashboard from './pages/Dashboard.jsx'

export default function App() {
  const [me, setMe] = useState(null)
  const [loading, setLoading] = useState(true)
  const navigate = useNavigate()
  const location = useLocation()

  useEffect(() => {
    api.me()
      .then((u) => setMe(u))
      .catch(() => setMe(null))
      .finally(() => setLoading(false))
  }, [location.pathname])

  const handleLogout = async () => {
    try { await api.logout() } catch {}
    setMe(null)
    navigate('/')
  }

  return (
    <div className="app">
      <header className="topbar">
        <Link to="/" className="brand">
          <span className="brand-dot" />
          <span>BioGuard <span className="brand-sub">/ Behavioural Biometrics</span></span>
        </Link>
        <nav className="topnav">
          {me ? (
            <>
              <Link to="/dashboard">Dashboard</Link>
              <span className="nav-user">{me.username}</span>
              <button onClick={handleLogout} className="btn btn-ghost">Log out</button>
            </>
          ) : (
            <>
              <Link to="/login">Login</Link>
              <Link to="/register" className="btn btn-primary btn-sm">Register</Link>
            </>
          )}
        </nav>
      </header>

      <main className="main">
        {loading ? (
          <div className="loading">Loading…</div>
        ) : (
          <Routes>
            <Route path="/" element={<Welcome me={me} />} />
            <Route path="/register" element={<Register onDone={() => navigate('/login')} />} />
            <Route path="/login" element={<Login onSuccess={() => navigate('/dashboard')} />} />
            <Route path="/dashboard" element={<Dashboard me={me} />} />
          </Routes>
        )}
      </main>

      <footer className="footer">
        <div>BioGuard · Capstone 2026 · Team 1 · Guide: Prof. Rajkumar</div>
        <div className="footer-sub">Isolation Forest · Keystroke Dynamics · Mouse Patterns</div>
      </footer>
    </div>
  )
}
