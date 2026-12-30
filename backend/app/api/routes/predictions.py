from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.waste import Prediction, WasteBin
from app.schemas.waste import (
    PaginatedPredictionsResponse,
    PredictionOut,
    PredictionRequest,
)
from app.services.prediction_service import generate_and_save_prediction

router = APIRouter(prefix="/predictions", tags=["predictions"])


@router.get("", response_model=PaginatedPredictionsResponse)
def list_predictions(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
    bin_id: Optional[int] = Query(default=None, ge=1),
    db: Session = Depends(get_db),
) -> PaginatedPredictionsResponse:
    """List historical predictions with optional bin filter and pagination."""
    stmt = select(Prediction, WasteBin.bin_code, WasteBin.name).join(
        WasteBin, Prediction.bin_id == WasteBin.id
    )
    count_stmt = select(func.count(Prediction.id))

    if bin_id is not None:
        stmt = stmt.where(Prediction.bin_id == bin_id)
        count_stmt = count_stmt.where(Prediction.bin_id == bin_id)

    total = db.execute(count_stmt).scalar_one()
    rows = db.execute(
        stmt.order_by(desc(Prediction.prediction_timestamp)).offset(skip).limit(limit)
    ).all()

    items = [
        PredictionOut(
            id=pred.id,
            bin_id=pred.bin_id,
            bin_code=code,
            bin_name=name,
            predicted_time_until_full_hours=pred.predicted_time_until_full_hours,
            prediction_timestamp=pred.prediction_timestamp,
            model_version=pred.model_version,
            input_snapshot=pred.input_snapshot,
            policy_note=pred.policy_note,
        )
        for pred, code, name in rows
    ]
    return PaginatedPredictionsResponse(items=items, total=total, skip=skip, limit=limit)


@router.post("/predict", response_model=PredictionOut, status_code=status.HTTP_201_CREATED)
def create_prediction(
    payload: PredictionRequest, db: Session = Depends(get_db)
) -> PredictionOut:
    """Generate a fill-time prediction for a waste bin using the trained ML model."""
    bin_obj = db.get(WasteBin, payload.bin_id)
    if bin_obj is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Waste bin not found.")

    try:
        pred = generate_and_save_prediction(
            db,
            bin_obj,
            recent_generation_rate_pct_per_hour=payload.recent_generation_rate_pct_per_hour,
            hour_of_day=payload.hour_of_day,
            day_of_week=payload.day_of_week,
            prev_fill_level_4h=payload.prev_fill_level_4h,
        )
    except FileNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        )

    return PredictionOut(
        id=pred.id,
        bin_id=pred.bin_id,
        bin_code=bin_obj.bin_code,
        bin_name=bin_obj.name,
        predicted_time_until_full_hours=pred.predicted_time_until_full_hours,
        prediction_timestamp=pred.prediction_timestamp,
        model_version=pred.model_version,
        input_snapshot=pred.input_snapshot,
        policy_note=pred.policy_note,
    )
