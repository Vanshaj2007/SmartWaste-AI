"""Service layer for generating and persisting bin fill-time predictions."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.ml.predictor import FillTimePredictor
from app.models.waste import BinReading, Prediction, WasteBin

_predictor_instance: Optional[FillTimePredictor] = None


def get_predictor() -> FillTimePredictor:
    global _predictor_instance
    if _predictor_instance is None:
        settings = get_settings()
        _predictor_instance = FillTimePredictor(Path(settings.MODEL_ARTIFACT_DIR))
        try:
            _predictor_instance.load()
        except FileNotFoundError:
            # Will raise on predict() if still missing; health endpoint reports model_loaded=False
            pass
    return _predictor_instance


def estimate_recent_generation_rate(db: Session, bin_obj: WasteBin) -> tuple[float, Optional[float]]:
    """Estimate recent fill rate (%/hour) and 4h-prior fill level from BinReadings."""
    readings = list(
        db.execute(
            select(BinReading)
            .where(BinReading.bin_id == bin_obj.id)
            .order_by(desc(BinReading.reading_timestamp))
            .limit(5)
        ).scalars()
    )
    if len(readings) >= 2:
        newest = readings[0]
        oldest = readings[-1]
        dt_hours = (newest.reading_timestamp - oldest.reading_timestamp).total_seconds() / 3600.0
        if dt_hours >= 0.25:
            rate = max(0.2, (newest.observed_fill_level - oldest.observed_fill_level) / dt_hours)
            return round(min(rate, 12.0), 3), round(oldest.observed_fill_level, 2)

    # Fallback conservative rate when insufficient reading history exists
    return 1.8, max(0.0, round(bin_obj.current_fill_level - 7.2, 2))


def generate_and_save_prediction(
    db: Session,
    bin_obj: WasteBin,
    *,
    recent_generation_rate_pct_per_hour: Optional[float] = None,
    hour_of_day: Optional[int] = None,
    day_of_week: Optional[int] = None,
    prev_fill_level_4h: Optional[float] = None,
) -> Prediction:
    """Run ML inference for a bin and persist the resulting Prediction record."""
    now = datetime.now(timezone.utc)
    est_rate, est_prev_4h = estimate_recent_generation_rate(db, bin_obj)

    rate = (
        recent_generation_rate_pct_per_hour
        if recent_generation_rate_pct_per_hour is not None
        else est_rate
    )
    prev_4h = prev_fill_level_4h if prev_fill_level_4h is not None else est_prev_4h
    hod = hour_of_day if hour_of_day is not None else now.hour
    dow = day_of_week if day_of_week is not None else now.weekday()

    predictor = get_predictor()
    result = predictor.predict(
        current_fill_level=bin_obj.current_fill_level,
        recent_generation_rate_pct_per_hour=rate,
        capacity_liters=bin_obj.capacity_liters,
        hour_of_day=hod,
        day_of_week=dow,
        prev_fill_level_4h=prev_4h,
    )

    pred_row = Prediction(
        bin_id=bin_obj.id,
        predicted_time_until_full_hours=result.predicted_time_until_full_hours,
        prediction_timestamp=now,
        model_version=result.model_version,
        input_snapshot=result.features_used,
        policy_note=result.policy_note,
    )
    db.add(pred_row)
    db.commit()
    db.refresh(pred_row)
    return pred_row
