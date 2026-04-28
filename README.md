# AI-Powered Behavioural Biometrics & Anomaly Detection

A capstone project that detects account takeover and identity theft using **keystroke dynamics** and **mouse navigation patterns**, scored by an **Isolation Forest** anomaly detection model.

## How it works

1. **Registration** — User creates an account and types a passphrase 5 times. The frontend silently records keystroke timings (dwell + flight), typing speed, backspace usage, mouse movement, and click intervals. The backend trains a personalised Isolation Forest model on these 5 samples.
2. **Login** — User enters credentials. The same biometric signals are captured live and scored against their personal model.
3. **Decision** — A trust score 0–100 is shown:
   - **Green (≥ 70)** — Allow login
   - **Yellow (40–69)** — Step-up auth (in a real system, OTP)
   - **Red (< 40)** — Likely impostor; block

## Tech Stack

| Layer | Tool |
|-------|------|
| Frontend | React 18 + Vite |
| Backend | FastAPI + Uvicorn |
| Database | SQLite (via SQLAlchemy) |
| ML | scikit-learn `IsolationForest` |
| Auth | bcrypt password hashing + session cookies |

## Project Layout

```
Capstone/
├── backend/
│   ├── main.py            # FastAPI app + all routes
│   ├── database.py        # SQLite + SQLAlchemy setup
│   ├── models.py          # ORM models
│   ├── schemas.py         # Pydantic request/response models
│   ├── auth.py            # password hashing
│   ├── ml.py              # feature extraction + Isolation Forest
│   └── requirements.txt
├── frontend/
│   ├── package.json
│   ├── vite.config.js
│   ├── index.html
│   └── src/
│       ├── main.jsx
│       ├── App.jsx
│       ├── api.js
│       ├── biometrics.js  # keystroke + mouse capture
│       ├── styles.css
│       └── pages/
│           ├── Welcome.jsx
│           ├── Register.jsx
│           ├── Login.jsx
│           └── Dashboard.jsx
├── start.sh               # one-command launcher (Mac/Linux)
├── start.bat              # one-command launcher (Windows)
└── README.md
```

## Quick Start

### 1. Backend

```bash
cd backend
python3 -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```

API runs on `http://localhost:8000`. Interactive docs at `http://localhost:8000/docs`.

### 2. Frontend

```bash
cd frontend
npm install
npm run dev
```

Frontend runs on `http://localhost:5173`.

### 3. One-command launch

From the project root:

```bash
./start.sh        # Mac/Linux
start.bat         # Windows
```

## Demo Flow (for viva)

1. Open `http://localhost:5173`
2. Click **Register**, fill in details, type the passphrase 5 times
3. Log out, then **Login** with correct password — observe high trust score
4. Open an incognito window, **Login** with same credentials but different typing rhythm — observe low trust score
5. Show the dashboard with login history + score chart

## Feature Vector

Each typing session produces an 11-dimensional feature vector:

| # | Feature | Description |
|---|---------|-------------|
| 1 | `avg_dwell_ms` | Mean key hold time |
| 2 | `std_dwell_ms` | Std-dev of key hold time |
| 3 | `avg_flight_ms` | Mean time between consecutive keys |
| 4 | `std_flight_ms` | Std-dev of flight time |
| 5 | `typing_speed_cps` | Characters per second |
| 6 | `total_duration_ms` | Total session length |
| 7 | `backspace_count` | Number of corrections |
| 8 | `backspace_ratio` | Corrections / total keys |
| 9 | `mouse_path_px` | Total mouse travel distance |
| 10 | `avg_mouse_speed` | Mean mouse velocity |
| 11 | `click_count` | Total clicks during session |

## Why Isolation Forest

- **Unsupervised** — no labelled fraud data needed; trains on the user's own normal behaviour.
- **Small-sample friendly** — 5 samples is enough to define a personal baseline.
- **Fast** — sub-millisecond inference per login.
- **Interpretable** — anomalies need fewer random splits to isolate, easy to explain.

The model is per-user and stored as a serialised pickle blob in the database, retrieved and used at every login attempt.

## Team

Tejes J (22BBTCA155) · Rohit V (22BBTCA162) · Rupesh P (22BBTCA134) · Sharan S (22BBTCA142)
Guide: Prof. Rajkumar
