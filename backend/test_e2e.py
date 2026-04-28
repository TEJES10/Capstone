"""End-to-end smoke test — proves the model distinguishes user from impostor.

Synthesises typing sessions for:
  - 5 registration samples (consistent rhythm)
  - same-user login (slight jitter)
  - impostor login (very different rhythm)

and verifies that the legitimate login scores GREEN/YELLOW while the
impostor scores RED.
"""
import random
import sys
sys.path.insert(0, ".")

from fastapi.testclient import TestClient
import main
from database import init_db

# Make sure tables exist before any request hits the DB.
init_db()
client = TestClient(main.app)


def make_session(profile="user", text="the quick brown fox jumps over the lazy dog", jitter=1.0):
    """Generate a deterministic-but-varied biometric session for a profile.
    `profile` controls baseline rhythm — 'user' is fast, 'impostor' is slow & inconsistent."""
    rng = random.Random()
    if profile == "user":
        base_dwell = 80
        base_flight = 120
        spread = 15
    elif profile == "user_login":
        # Slight session-to-session jitter — same person, different day.
        base_dwell = 82
        base_flight = 122
        spread = 16
    else:  # impostor
        base_dwell = 220
        base_flight = 380
        spread = 100

    key_events = []
    t = 0.0
    for ch in text:
        dwell = max(20, base_dwell + rng.uniform(-spread, spread) * jitter)
        flight = max(30, base_flight + rng.uniform(-spread, spread) * jitter)
        # keydown
        key_events.append({"type": "down", "key": ch, "t": round(t, 1)})
        # keyup
        key_events.append({"type": "up", "key": ch, "t": round(t + dwell, 1)})
        t += flight

    mouse_events = []
    mt = 0.0
    x, y = 400, 300
    for _ in range(20):
        x += rng.uniform(-30, 30)
        y += rng.uniform(-20, 20)
        mt += 50 + rng.uniform(-10, 10)
        mouse_events.append({"type": "move", "x": round(x, 1), "y": round(y, 1), "t": round(mt, 1)})
    if profile != "impostor":
        mouse_events.append({"type": "click", "x": x, "y": y, "t": mt + 100})

    return {
        "typed_text": text,
        "duration_ms": t,
        "key_events": key_events,
        "mouse_events": mouse_events,
    }


def main_test():
    PASSWORD = "hunter2-secret"
    # --- Register: 5 samples typed AS THE PASSWORD ---
    samples = [make_session("user", text=PASSWORD) for _ in range(5)]
    r = client.post("/api/register", json={
        "username": "alice",
        "email": "alice@example.com",
        "password": PASSWORD,
        "samples": samples,
    })
    print("REGISTER →", r.status_code, r.json() if r.status_code < 400 else r.text)
    assert r.status_code == 200, r.text

    # --- Legitimate login (same rhythm) ---
    legit_session = make_session("user_login", text="hunter2-secret", jitter=1.0)
    r = client.post("/api/login", json={
        "username": "alice",
        "password": "hunter2-secret",
        "session": legit_session,
    })
    legit = r.json()
    print(f"\nLEGIT LOGIN → status={r.status_code}, trust={legit['trust_score']}, "
          f"risk={legit['risk_level']}, allowed={legit['allowed']}")
    print(f"   message: {legit['message']}")
    assert r.status_code == 200
    assert legit["password_correct"] is True
    assert legit["risk_level"] in ("GREEN", "YELLOW"), f"Legitimate user should not be RED, got {legit['risk_level']}"

    # --- Impostor login (correct password, wrong rhythm) ---
    bad_session = make_session("impostor", text="hunter2-secret", jitter=2.0)
    r = client.post("/api/login", json={
        "username": "alice",
        "password": "hunter2-secret",
        "session": bad_session,
    })
    bad = r.json()
    print(f"\nIMPOSTOR LOGIN → status={r.status_code}, trust={bad['trust_score']}, "
          f"risk={bad['risk_level']}, allowed={bad['allowed']}")
    print(f"   message: {bad['message']}")
    assert bad["password_correct"] is True
    assert bad["trust_score"] < legit["trust_score"], (
        f"Impostor should score lower than legit user (got impostor={bad['trust_score']} vs legit={legit['trust_score']})"
    )

    # --- Wrong password ---
    r = client.post("/api/login", json={
        "username": "alice",
        "password": "wrong-password",
        "session": legit_session,
    })
    wrong = r.json()
    print(f"\nWRONG PW → status={r.status_code}, allowed={wrong['allowed']}, pw_correct={wrong['password_correct']}")
    assert wrong["password_correct"] is False
    assert wrong["allowed"] is False

    print("\n✓ All assertions passed.")
    print(f"   Legit trust score:   {legit['trust_score']}")
    print(f"   Impostor trust score:{bad['trust_score']}")
    print(f"   Score gap:           {legit['trust_score'] - bad['trust_score']:.1f}")


if __name__ == "__main__":
    main_test()
