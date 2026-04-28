"""SQLAlchemy ORM models."""
from datetime import datetime
from sqlalchemy import Column, Integer, String, DateTime, Float, ForeignKey, LargeBinary, Boolean, Text
from sqlalchemy.orm import relationship

from database import Base


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(64), unique=True, index=True, nullable=False)
    email = Column(String(120), unique=True, index=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    # The trained Isolation Forest, pickled. Updated after registration.
    model_blob = Column(LargeBinary, nullable=True)
    # Cached feature stats (means, stds, train decision-function distribution)
    model_meta = Column(Text, nullable=True)  # JSON string

    samples = relationship("BiometricSample", back_populates="user", cascade="all, delete-orphan")
    attempts = relationship("LoginAttempt", back_populates="user", cascade="all, delete-orphan")


class BiometricSample(Base):
    """A typing+mouse sample recorded during registration training."""
    __tablename__ = "biometric_samples"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    # Stored feature vector as JSON for transparency / re-training
    features_json = Column(Text, nullable=False)

    # Individual metrics (also kept for dashboard display)
    avg_dwell_ms = Column(Float)
    avg_flight_ms = Column(Float)
    typing_speed_cps = Column(Float)

    user = relationship("User", back_populates="samples")


class LoginAttempt(Base):
    __tablename__ = "login_attempts"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    password_correct = Column(Boolean, nullable=False)
    trust_score = Column(Float)        # 0-100
    risk_level = Column(String(16))    # GREEN / YELLOW / RED
    decision_score = Column(Float)     # raw IsolationForest score
    allowed = Column(Boolean, default=False)

    # Snapshot of features used for this attempt (debugging + dashboard chart)
    features_json = Column(Text)

    user = relationship("User", back_populates="attempts")
