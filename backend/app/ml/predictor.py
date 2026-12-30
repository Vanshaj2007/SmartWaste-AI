"""Model loading and inference wrapper for SmartWaste AI."""

from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
from typing import Any, Optional

import joblib
import pandas as pd

from app.ml.generate_data import FEATURE_COLUMNS


MAX_PREDICTION_HOURS = 720.0  # 30 days upper bound for sanity clamping


@dataclass
class PredictionResult:
    predicted_time_until_full_hours: float
    model_version: str
    features_used: dict[str, float | int]
    policy_note: Optional[str] = None


class FillTimePredictor:
    """Loads a trained RandomForestRegressor and serves validated predictions."""

    def __init__(self, artifact_dir: Path) -> None:
        self.artifact_dir = Path(artifact_dir)
        self.model_path = self.artifact_dir / "fill_time_rf_model.joblib"
        self.metadata_path = self.artifact_dir / "model_metadata.json"
        self._model = None
        self._metadata: dict[str, Any] = {}

    def is_loaded(self) -> bool:
        return self._model is not None

    def load(self) -> None:
        if not self.model_path.exists():
            raise FileNotFoundError(
                f"Trained model not found at {self.model_path}. "
                "Run `python -m app.ml.train` to generate and train the model."
            )
        self._model = joblib.load(self.model_path)
        if self.metadata_path.exists():
            with self.metadata_path.open("r", encoding="utf-8") as f:
                self._metadata = json.load(f)
        else:
            self._metadata = {"model_version": "rf-unknown", "features": FEATURE_COLUMNS}

    def get_metadata(self) -> dict[str, Any]:
        if not self._metadata and self.metadata_path.exists():
            with self.metadata_path.open("r", encoding="utf-8") as f:
                self._metadata = json.load(f)
        return self._metadata

    def predict(
        self,
        *,
        current_fill_level: float,
        recent_generation_rate_pct_per_hour: float,
        capacity_liters: float,
        hour_of_day: int,
        day_of_week: int,
        prev_fill_level_4h: Optional[float] = None,
    ) -> PredictionResult:
        """Validate inputs, apply capacity policy, and return predicted hours until full."""
        if not (0.0 <= current_fill_level <= 100.0):
            raise ValueError("current_fill_level must be between 0 and 100.")
        if recent_generation_rate_pct_per_hour < 0.0:
            raise ValueError("recent_generation_rate_pct_per_hour cannot be negative.")
        if capacity_liters <= 0.0:
            raise ValueError("capacity_liters must be greater than 0.")
        if not (0 <= hour_of_day <= 23):
            raise ValueError("hour_of_day must be between 0 and 23.")
        if not (0 <= day_of_week <= 6):
            raise ValueError("day_of_week must be between 0 and 6.")

        is_weekend = 1 if day_of_week >= 5 else 0
        if prev_fill_level_4h is None:
            prev_fill_level_4h = max(
                0.0, round(current_fill_level - recent_generation_rate_pct_per_hour * 4.0, 2)
            )
        else:
            prev_fill_level_4h = max(0.0, min(100.0, float(prev_fill_level_4h)))

        features_dict: dict[str, float | int] = {
            "current_fill_level": float(current_fill_level),
            "recent_generation_rate_pct_per_hour": float(recent_generation_rate_pct_per_hour),
            "capacity_liters": float(capacity_liters),
            "hour_of_day": int(hour_of_day),
            "day_of_week": int(day_of_week),
            "is_weekend": int(is_weekend),
            "prev_fill_level_4h": float(prev_fill_level_4h),
        }

        model_version = self.get_metadata().get("model_version", "rf-v1.0.0-synthetic")

        # Documented policy for bins already at or above capacity
        if current_fill_level >= 100.0:
            return PredictionResult(
                predicted_time_until_full_hours=0.0,
                model_version=model_version,
                features_used=features_dict,
                policy_note="Bin is at 100% capacity; immediate collection required (0.0h remaining).",
            )

        if self._model is None:
            self.load()

        input_df = pd.DataFrame([features_dict], columns=FEATURE_COLUMNS)
        raw_pred = float(self._model.predict(input_df)[0])
        clamped_pred = round(max(0.0, min(MAX_PREDICTION_HOURS, raw_pred)), 2)

        policy_note = None
        if raw_pred < 0.0 or raw_pred > MAX_PREDICTION_HOURS:
            policy_note = f"Raw model output ({raw_pred:.2f}h) clamped to [0, {MAX_PREDICTION_HOURS}]h."

        return PredictionResult(
            predicted_time_until_full_hours=clamped_pred,
            model_version=model_version,
            features_used=features_dict,
            policy_note=policy_note,
        )
