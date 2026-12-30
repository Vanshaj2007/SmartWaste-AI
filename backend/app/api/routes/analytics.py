from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session, joinedload

from app.api.routes.optimization import _serialize_run
from app.core.config import get_settings
from app.db.session import get_db
from app.models.waste import BinReading, CollectionRun, CollectionStop, Prediction, WasteBin
from app.schemas.waste import AnalyticsSummaryResponse, BinReadingOut, FillDistributionBucket
from app.services.prediction_service import get_predictor

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("/summary", response_model=AnalyticsSummaryResponse)
def get_analytics_summary(
    days: Optional[int] = Query(default=None, ge=1, le=365),
    db: Session = Depends(get_db),
) -> AnalyticsSummaryResponse:
    """Aggregate system metrics, fill distribution, recent readings, and model metadata."""
    settings = get_settings()
    bins = list(db.execute(select(WasteBin)).scalars())

    total_bins = len(bins)
    active_bins = sum(1 for b in bins if b.status == "active")
    urgent_bins = sum(1 for b in bins if b.current_fill_level >= 75.0)
    average_fill = (
        round(sum(b.current_fill_level for b in bins) / total_bins, 2) if total_bins > 0 else 0.0
    )

    pred_count_stmt = select(func.count(Prediction.id))
    run_count_stmt = select(func.count(CollectionRun.id))
    readings_stmt = select(BinReading)

    if days is not None:
        cutoff = datetime.now(timezone.utc) - timedelta(days=days)
        pred_count_stmt = pred_count_stmt.where(Prediction.prediction_timestamp >= cutoff)
        run_count_stmt = run_count_stmt.where(CollectionRun.created_at >= cutoff)
        readings_stmt = readings_stmt.where(BinReading.reading_timestamp >= cutoff)

    total_predictions = db.execute(pred_count_stmt).scalar_one()
    total_runs = db.execute(run_count_stmt).scalar_one()

    latest_run_row = db.execute(
        select(CollectionRun)
        .options(joinedload(CollectionRun.stops).joinedload(CollectionStop.bin))
        .order_by(desc(CollectionRun.created_at))
        .limit(1)
    ).unique().scalar_one_or_none()

    buckets = [
        ("0-25%", 0, 25),
        ("25-50%", 25, 50),
        ("50-75%", 50, 75),
        ("75-100%", 75, 101),
    ]
    fill_distribution = [
        FillDistributionBucket(
            range_label=label,
            count=sum(1 for b in bins if low <= b.current_fill_level < high),
        )
        for label, low, high in buckets
    ]

    recent_readings = list(
        db.execute(readings_stmt.order_by(desc(BinReading.reading_timestamp)).limit(40)).scalars()
    )

    predictor = get_predictor()
    model_metadata = predictor.get_metadata() or None

    return AnalyticsSummaryResponse(
        total_bins=total_bins,
        active_bins=active_bins,
        urgent_bins=urgent_bins,
        average_fill_level=average_fill,
        total_predictions=total_predictions,
        total_collection_runs=total_runs,
        using_simulated_data=settings.USING_SIMULATED_DATA,
        latest_route=_serialize_run(latest_run_row) if latest_run_row else None,
        fill_distribution=fill_distribution,
        recent_readings=[BinReadingOut.model_validate(r) for r in recent_readings],
        model_metadata=model_metadata,
    )
