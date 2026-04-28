import { Link } from 'react-router-dom'

export default function Welcome({ me }) {
  return (
    <div className="welcome">
      <div className="hero">
        <div className="hero-tag">AI-Powered Behavioural Biometrics</div>
        <h1>Beyond passwords.<br/>We recognise <span className="accent">how you type.</span></h1>
        <p className="hero-sub">
          Account takeover and identity theft slip past passwords every day. BioGuard
          builds a personal model of your keystroke rhythm and mouse patterns,
          and uses an Isolation Forest to flag any login that doesn't feel like you.
        </p>

        <div className="cta-row">
          {me ? (
            <Link to="/dashboard" className="btn btn-primary btn-lg">Go to dashboard →</Link>
          ) : (
            <>
              <Link to="/register" className="btn btn-primary btn-lg">I'm new — Register</Link>
              <Link to="/login" className="btn btn-secondary btn-lg">Returning — Log in</Link>
            </>
          )}
        </div>
      </div>

      <div className="feature-grid">
        <div className="feature-card">
          <div className="feature-icon">⌨</div>
          <h3>Keystroke dynamics</h3>
          <p>Dwell time, flight time, typing speed and backspace behaviour are unique to each person.</p>
        </div>
        <div className="feature-card">
          <div className="feature-icon">🖱</div>
          <h3>Mouse navigation</h3>
          <p>Path length, average speed and click cadence form a second behavioural fingerprint.</p>
        </div>
        <div className="feature-card">
          <div className="feature-icon">🌲</div>
          <h3>Isolation Forest</h3>
          <p>A per-user model trained on your normal behaviour. Anomalies isolate quickly under random splits.</p>
        </div>
        <div className="feature-card">
          <div className="feature-icon">🛡</div>
          <h3>Risk-scored login</h3>
          <p>Every login produces a 0–100 trust score and a green / yellow / red decision.</p>
        </div>
      </div>
    </div>
  )
}
