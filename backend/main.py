"""FastAPI app — registration, login (with biometric scoring), dashboard."""
import json
import os
import secrets
from datetime import datetime
from typing import Optional

from fastapi import FastAPI, Depends, HTTPException, status, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

import models
import schemas
from auth import hash_password, verify_password
from database import init_db, get_db
from ml import UserBiometricModel, extract_features

app = FastAPI(
    title="Behavioural Biometrics & Anomaly Detection API",
    version="1.0.0",
    description="Capstone project: AI-powered keystroke & mouse-pattern based ATO/identity-theft defence.",
)

# CORS — Vite dev server runs on 5173
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:5174",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------- Naive in-memory session store (good enough for capstone demo) ----------
SESSIONS: dict[str, int] = {}  # session_id -> user_id


def current_user(request: Request, db: Session = Depends(get_db)) -> models.User:
    sid = request.cookies.get("sid")
    if not sid or sid not in SESSIONS:
        raise HTTPException(status_code=401, detail="Not logged in")
    user = db.query(models.User).get(SESSIONS[sid])
    if not user:
        raise HTTPException(status_code=401, detail="User not found")
    return user


@app.on_event("startup")
def on_startup():
    init_db()


@app.get("/")
def root():
    return {
        "name": "Behavioural Biometrics API",
        "status": "ok",
        "endpoints": ["/api/register", "/api/login", "/api/me", "/api/dashboard", "/api/logout"],
    }


@app.get("/api/health")
def health():
    return {"status": "ok", "time": datetime.utcnow().isoformat()}


# -------------------- Registration --------------------

@app.post("/api/register", response_model=schemas.RegisterResponse)
def register(payload: schemas.RegisterRequest, db: Session = Depends(get_db)):
    # Uniqueness checks
    if db.query(models.User).filter(models.User.username == payload.username).first():
        raise HTTPException(status_code=400, detail="Username already taken")
    if db.query(models.User).filter(models.User.email == payload.email).first():
        raise HTTPException(status_code=400, detail="Email already registered")

    # Extract features for each training sample
    sample_dicts = []
    for sess in payload.samples:
        feats = extract_features(sess.model_dump())
        sample_dicts.append(feats)

    # Train per-user Isolation Forest
    model = UserBiometricModel()
    model.train(sample_dicts)

    # Persist user
    user = models.User(
        username=payload.username,
        email=payload.email,
        password_hash=hash_password(payload.password),
        model_blob=model.to_blob(),
        model_meta=model.meta_json(),
    )
    db.add(user)
    db.flush()  # get user.id

    # Persist each training sample (for transparency / dashboard)
    for feats in sample_dicts:
        s = models.BiometricSample(
            user_id=user.id,
            features_json=json.dumps(feats),
            avg_dwell_ms=feats["avg_dwell_ms"],
            avg_flight_ms=feats["avg_flight_ms"],
            typing_speed_cps=feats["typing_speed_cps"],
        )
        db.add(s)

    db.commit()

    return schemas.RegisterResponse(
        user_id=user.id,
        username=user.username,
        samples_used=len(sample_dicts),
        message=f"Registered {user.username}. Behavioural baseline trained on {len(sample_dicts)} samples.",
    )


# -------------------- Login --------------------

@app.post("/api/login", response_model=schemas.LoginResponse)
def login(payload: schemas.LoginRequest, response: Response, db: Session = Depends(get_db)):
    user = db.query(models.User).filter(models.User.username == payload.username).first()

    # Generic message for username not found (don't leak existence)
    if not user:
        raise HTTPException(status_code=401, detail="Invalid username or password")

    pw_ok = verify_password(payload.password, user.password_hash)

    # Compute biometric features even if password wrong — interesting log signal
    feats = extract_features(payload.session.model_dump())
    score_data = {
        "trust_score": 0.0,
        "risk_level": "RED",
        "decision_score": 0.0,
        "feature_breakdown": {},
    }
    if user.model_blob:
        try:
            model = UserBiometricModel.from_blob(user.model_blob)
            score_data = model.score(feats)
        except Exception as e:
            score_data["feature_breakdown"] = {"error": str(e)}

    trust = float(score_data["trust_score"])
    risk = score_data["risk_level"]
    allowed = bool(pw_ok and trust >= 40)  # Yellow still allowed (would step-up in prod)

    # Log attempt
    attempt = models.LoginAttempt(
        user_id=user.id,
        password_correct=pw_ok,
        trust_score=trust,
        risk_level=risk,
        decision_score=float(score_data["decision_score"]),
        allowed=allowed,
        features_json=json.dumps(feats),
    )
    db.add(attempt)
    db.commit()

    # Issue session cookie if fully allowed
    if allowed:
        sid = secrets.token_urlsafe(32)
        SESSIONS[sid] = user.id
        response.set_cookie(
            key="sid",
            value=sid,
            httponly=True,
            samesite="lax",
            max_age=60 * 60 * 8,
        )

    if not pw_ok:
        message = "Incorrect password."
    elif risk == "GREEN":
        message = "Welcome back. Behavioural pattern matches."
    elif risk == "YELLOW":
        message = "Login allowed but typing pattern differs from your baseline. In production we'd ask for OTP."
    else:
        message = "Behavioural pattern very different from baseline. Login blocked. (In a real deployment, an OTP would unlock.)"

    return schemas.LoginResponse(
        success=allowed,
        password_correct=pw_ok,
        trust_score=trust,
        risk_level=risk,
        decision_score=float(score_data["decision_score"]),
        allowed=allowed,
        message=message,
        feature_breakdown=score_data["feature_breakdown"],
    )


# -------------------- Logout --------------------

@app.post("/api/logout")
def logout(request: Request, response: Response):
    sid = request.cookies.get("sid")
    if sid and sid in SESSIONS:
        SESSIONS.pop(sid, None)
    response.delete_cookie("sid")
    return {"success": True}


# -------------------- Current user --------------------

@app.get("/api/me")
def me(user: models.User = Depends(current_user)):
    return {
        "id": user.id,
        "username": user.username,
        "email": user.email,
        "created_at": user.created_at.isoformat(),
    }


# -------------------- Dashboard --------------------

@app.get("/api/dashboard", response_model=schemas.DashboardResponse)
def dashboard(user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    attempts = (
        db.query(models.LoginAttempt)
        .filter(models.LoginAttempt.user_id == user.id)
        .order_by(models.LoginAttempt.created_at.desc())
        .limit(25)
        .all()
    )
    samples = db.query(models.BiometricSample).filter(models.BiometricSample.user_id == user.id).all()

    avg_dwell = sum(s.avg_dwell_ms for s in samples) / len(samples) if samples else None
    avg_flight = sum(s.avg_flight_ms for s in samples) / len(samples) if samples else None
    avg_speed = sum(s.typing_speed_cps for s in samples) / len(samples) if samples else None

    return schemas.DashboardResponse(
        user_id=user.id,
        username=user.username,
        email=user.email,
        created_at=user.created_at,
        sample_count=len(samples),
        attempts=[schemas.AttemptOut.model_validate(a) for a in attempts],
        avg_dwell_ms=round(avg_dwell, 2) if avg_dwell else None,
        avg_flight_ms=round(avg_flight, 2) if avg_flight else None,
        typing_speed_cps=round(avg_speed, 2) if avg_speed else None,
    )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
