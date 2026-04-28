"""Behavioural-biometrics feature extraction + Isolation Forest scoring.

The model is per-user: trained on 3-15 typing samples taken at registration,
then used at every login to decide if the live behaviour matches the baseline.

Feature vector (11-D):
    1.  avg_dwell_ms        — mean time a key is held
    2.  std_dwell_ms        — variation in key-hold time
    3.  avg_flight_ms       — mean gap between consecutive keys
    4.  std_flight_ms       — variation in inter-key gap
    5.  typing_speed_cps    — characters/second
    6.  total_duration_ms   — full session length
    7.  backspace_count     — corrections
    8.  backspace_ratio     — corrections / keystrokes
    9.  mouse_path_px       — sum of euclidean distances between mouse points
    10. avg_mouse_speed     — pixels/ms
    11. click_count         — total clicks during the session
"""
from __future__ import annotations

import json
import math
import pickle
from typing import Any, Dict, List

import numpy as np
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler


FEATURE_NAMES = [
    "avg_dwell_ms",
    "std_dwell_ms",
    "avg_flight_ms",
    "std_flight_ms",
    "typing_speed_cps",
    "total_duration_ms",
    "backspace_count",
    "backspace_ratio",
    "mouse_path_px",
    "avg_mouse_speed",
    "click_count",
]

# Weights applied during the trust-score distance calculation.
# Keystroke timing is the strongest behavioural signal so it dominates;
# mouse signals are softer because they vary more between sessions even
# for the same user.
FEATURE_WEIGHTS = {
    "avg_dwell_ms":      1.0,
    "std_dwell_ms":      0.8,
    "avg_flight_ms":     1.0,
    "std_flight_ms":     0.8,
    "typing_speed_cps":  1.0,
    "total_duration_ms": 0.6,
    "backspace_count":   0.4,
    "backspace_ratio":   0.7,
    "mouse_path_px":     0.3,
    "avg_mouse_speed":   0.3,
    "click_count":       0.2,
}


# -------------------- Feature extraction --------------------

def extract_features(session: Dict[str, Any]) -> Dict[str, float]:
    """Turn a raw biometric session into the named feature dict."""
    key_events = session.get("key_events", []) or []
    mouse_events = session.get("mouse_events", []) or []
    duration_ms = float(session.get("duration_ms") or 0.0)

    # ----- Keystroke timing -----
    # Pair each keydown with its matching keyup to compute dwell.
    dwell_times: List[float] = []
    pending: Dict[str, float] = {}  # key -> down_time
    keydowns: List[Dict[str, Any]] = []

    for ev in key_events:
        k = ev.get("key", "")
        t = float(ev.get("t", 0.0))
        if ev.get("type") == "down":
            pending[k] = t
            keydowns.append({"key": k, "t": t})
        elif ev.get("type") == "up":
            if k in pending:
                dwell = max(0.0, t - pending[k])
                # Cap absurd dwell (key held while user thinks)
                if dwell <= 2000:
                    dwell_times.append(dwell)
                pending.pop(k, None)

    # Flight time = next-down minus previous-down (time between key presses)
    flight_times: List[float] = []
    for i in range(1, len(keydowns)):
        gap = keydowns[i]["t"] - keydowns[i - 1]["t"]
        if 0 <= gap <= 5000:  # ignore long pauses (>5s)
            flight_times.append(gap)

    backspace_count = sum(1 for ev in key_events
                          if ev.get("type") == "down" and ev.get("key") == "Backspace")
    keystroke_count = max(1, len(keydowns))

    # ----- Mouse motion -----
    moves = [m for m in mouse_events if m.get("type") == "move"]
    clicks = [m for m in mouse_events if m.get("type") == "click"]

    path_px = 0.0
    speeds: List[float] = []
    for i in range(1, len(moves)):
        dx = float(moves[i]["x"]) - float(moves[i - 1]["x"])
        dy = float(moves[i]["y"]) - float(moves[i - 1]["y"])
        dt = float(moves[i]["t"]) - float(moves[i - 1]["t"]) or 1.0
        dist = math.hypot(dx, dy)
        path_px += dist
        if dt > 0:
            speeds.append(dist / dt)

    # ----- Aggregate -----
    typed_chars = max(1, len(session.get("typed_text", "")))
    duration_s = max(0.001, duration_ms / 1000.0)

    feats = {
        "avg_dwell_ms": float(np.mean(dwell_times)) if dwell_times else 0.0,
        "std_dwell_ms": float(np.std(dwell_times)) if dwell_times else 0.0,
        "avg_flight_ms": float(np.mean(flight_times)) if flight_times else 0.0,
        "std_flight_ms": float(np.std(flight_times)) if flight_times else 0.0,
        "typing_speed_cps": typed_chars / duration_s,
        "total_duration_ms": duration_ms,
        "backspace_count": float(backspace_count),
        "backspace_ratio": backspace_count / keystroke_count,
        "mouse_path_px": path_px,
        "avg_mouse_speed": float(np.mean(speeds)) if speeds else 0.0,
        "click_count": float(len(clicks)),
    }
    return feats


def features_to_vector(feats: Dict[str, float]) -> np.ndarray:
    return np.array([feats[name] for name in FEATURE_NAMES], dtype=float)


# -------------------- Model --------------------

class UserBiometricModel:
    """Encapsulates the per-user Isolation Forest plus its calibration stats.

    Trust score = blend of two signals:
      1. Isolation Forest decision_function — robust in-distribution check
      2. Standardised Euclidean distance to training centroid — does NOT saturate
         for far-out impostors, giving clear separation.
    """

    def __init__(self):
        self.scaler: StandardScaler | None = None
        self.iforest: IsolationForest | None = None
        self.train_decision_scores: List[float] = []
        self.train_distances: List[float] = []   # distances from training centroid
        self.feature_means: List[float] = []
        self.feature_stds: List[float] = []

    # ---------- Training ----------
    def train(self, samples: List[Dict[str, float]]) -> None:
        """Train on a list of feature dicts (3-15 samples)."""
        X = np.vstack([features_to_vector(s) for s in samples])

        self.scaler = StandardScaler()
        Xs = self.scaler.fit_transform(X)

        self.iforest = IsolationForest(
            n_estimators=100,
            contamination="auto",
            random_state=42,
        )
        self.iforest.fit(Xs)

        # In standardised space the centroid is at the origin.
        # Use weighted distance so keystroke timing dominates over noisier
        # mouse signals.
        weights = np.array([FEATURE_WEIGHTS[n] for n in FEATURE_NAMES])
        self.train_decision_scores = self.iforest.decision_function(Xs).tolist()
        self.train_distances = [
            float(np.linalg.norm(Xs[i] * weights)) for i in range(len(Xs))
        ]
        self.feature_means = X.mean(axis=0).tolist()
        self.feature_stds = (X.std(axis=0) + 1e-6).tolist()

    # ---------- Scoring ----------
    def score(self, feats: Dict[str, float]) -> Dict[str, Any]:
        """Return trust_score (0-100), risk level, raw decision score, breakdown."""
        if self.iforest is None or self.scaler is None:
            raise RuntimeError("Model not trained")

        x = features_to_vector(feats).reshape(1, -1)
        xs = self.scaler.transform(x)

        # ----- Signal 1: Isolation Forest decision -----
        decision = float(self.iforest.decision_function(xs)[0])

        train_d = np.array(self.train_decision_scores)
        train_d_min = float(train_d.min())
        train_d_mean = float(train_d.mean())

        if decision >= train_d_mean:
            iforest_trust = 95.0
        elif decision >= train_d_min:
            span = max(1e-3, train_d_mean - train_d_min)
            iforest_trust = 75.0 + (decision - train_d_min) / span * 20.0
        else:
            # Decision saturates for extreme outliers, so cap the penalty here
            iforest_trust = 60.0

        # ----- Signal 2: Distance to training centroid (does NOT saturate) -----
        weights = np.array([FEATURE_WEIGHTS[n] for n in FEATURE_NAMES])
        observed_dist = float(np.linalg.norm(xs[0] * weights))
        max_train_dist = max(self.train_distances) if self.train_distances else 1.0
        # Trust boundary = max(2x worst training distance, weighted sqrt(D)).
        # The weighted sqrt(D) floor prevents over-fitting when training
        # samples are unusually consistent (and the floor needs to scale
        # with the feature weights).
        weighted_floor = float(np.linalg.norm(weights))
        boundary = max(weighted_floor, max_train_dist * 2.0)
        ratio = observed_dist / boundary  # 0 = perfect match; 1 = at boundary; >1 = beyond

        if ratio <= 0.5:
            distance_trust = 95.0 + (1 - ratio / 0.5) * 5.0
        elif ratio <= 1.0:
            distance_trust = 70.0 + (1 - (ratio - 0.5) / 0.5) * 25.0
        elif ratio <= 2.0:
            distance_trust = 30.0 + (1 - (ratio - 1.0) / 1.0) * 40.0
        else:
            # exponential decay below 30
            distance_trust = 30.0 * math.exp(-0.5 * (ratio - 2.0))

        # ----- Blend -----
        # Weight distance higher because it discriminates extreme outliers cleanly.
        trust = 0.35 * iforest_trust + 0.65 * distance_trust
        trust = float(max(0.0, min(100.0, trust)))

        if trust >= 70:
            risk = "GREEN"
        elif trust >= 40:
            risk = "YELLOW"
        else:
            risk = "RED"

        # Per-feature deviation in standard deviations from baseline mean
        breakdown = {}
        for i, name in enumerate(FEATURE_NAMES):
            mean_i = self.feature_means[i]
            std_i = self.feature_stds[i]
            obs = float(x[0, i])
            z_score = (obs - mean_i) / std_i
            breakdown[name] = {
                "observed": round(obs, 3),
                "baseline_mean": round(mean_i, 3),
                "z_score": round(float(z_score), 3),
            }

        return {
            "trust_score": round(trust, 2),
            "risk_level": risk,
            "decision_score": round(decision, 4),
            "feature_breakdown": breakdown,
        }

    # ---------- Persistence ----------
    def to_blob(self) -> bytes:
        return pickle.dumps({
            "scaler": self.scaler,
            "iforest": self.iforest,
            "train_decision_scores": self.train_decision_scores,
            "train_distances": self.train_distances,
            "feature_means": self.feature_means,
            "feature_stds": self.feature_stds,
        })

    @classmethod
    def from_blob(cls, blob: bytes) -> "UserBiometricModel":
        data = pickle.loads(blob)
        m = cls()
        m.scaler = data["scaler"]
        m.iforest = data["iforest"]
        m.train_decision_scores = data["train_decision_scores"]
        m.train_distances = data.get("train_distances", [])
        m.feature_means = data["feature_means"]
        m.feature_stds = data["feature_stds"]
        return m

    def meta_json(self) -> str:
        return json.dumps({
            "feature_names": FEATURE_NAMES,
            "feature_means": [round(m, 3) for m in self.feature_means],
            "feature_stds": [round(s, 3) for s in self.feature_stds],
            "train_decision_scores": [round(s, 4) for s in self.train_decision_scores],
        })
