"""Pydantic request/response schemas."""
from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, EmailStr, Field


# ============ Biometric event payloads (from frontend) ============

class KeyEvent(BaseModel):
    type: str            # 'down' or 'up'
    key: str             # e.g. 'a', 'Backspace'
    t: float             # ms since session start


class MouseEvent(BaseModel):
    type: str            # 'move' or 'click'
    x: float
    y: float
    t: float


class BiometricSession(BaseModel):
    """One typing session worth of raw events."""
    typed_text: str = ""
    duration_ms: float
    key_events: List[KeyEvent] = Field(default_factory=list)
    mouse_events: List[MouseEvent] = Field(default_factory=list)


# ============ Auth payloads ============

class RegisterRequest(BaseModel):
    username: str = Field(min_length=3, max_length=64)
    email: EmailStr
    password: str = Field(min_length=6)
    samples: List[BiometricSession] = Field(min_length=3, max_length=15)


class LoginRequest(BaseModel):
    username: str
    password: str
    session: BiometricSession


# ============ Responses ============

class RegisterResponse(BaseModel):
    user_id: int
    username: str
    samples_used: int
    message: str


class LoginResponse(BaseModel):
    success: bool
    password_correct: bool
    trust_score: float
    risk_level: str          # GREEN / YELLOW / RED
    decision_score: float
    allowed: bool
    message: str
    feature_breakdown: dict


class AttemptOut(BaseModel):
    id: int
    created_at: datetime
    password_correct: bool
    trust_score: Optional[float]
    risk_level: Optional[str]
    allowed: bool

    class Config:
        from_attributes = True


class DashboardResponse(BaseModel):
    user_id: int
    username: str
    email: str
    created_at: datetime
    sample_count: int
    attempts: List[AttemptOut]
    avg_dwell_ms: Optional[float] = None
    avg_flight_ms: Optional[float] = None
    typing_speed_cps: Optional[float] = None
