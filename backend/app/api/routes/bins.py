from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import desc, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.waste import BinReading, Prediction, WasteBin
from app.schemas.waste import (
    BinReadingOut,
    PaginatedBinsResponse,
    WasteBinCreate,
    WasteBinDetailOut,
    WasteBinOut,
    WasteBinUpdate,
)

router = APIRouter(prefix="/bins", tags=["bins"])

URGENT_FILL_THRESHOLD = 75.0


def _to_bin_out(bin_obj: WasteBin, latest_pred_hours: Optional[float] = None) -> WasteBinOut:
    is_urgent = bin_obj.current_fill_level >= URGENT_FILL_THRESHOLD or (
        latest_pred_hours is not None and latest_pred_hours <= 12.0
    )
    return WasteBinOut(
        id=bin_obj.id,
        bin_code=bin_obj.bin_code,
        name=bin_obj.name,
        zone=bin_obj.zone,
        latitude=bin_obj.latitude,
        longitude=bin_obj.longitude,
        capacity_liters=bin_obj.capacity_liters,
        current_fill_level=bin_obj.current_fill_level,
        installation_date=bin_obj.installation_date,
        status=bin_obj.status,
        is_simulated=bin_obj.is_simulated,
        created_at=bin_obj.created_at,
        updated_at=bin_obj.updated_at,
        is_urgent=is_urgent,
        latest_predicted_hours=latest_pred_hours,
    )


@router.get("", response_model=PaginatedBinsResponse)
def list_bins(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
    q: Optional[str] = Query(default=None, max_length=100),
    zone: Optional[str] = Query(default=None, max_length=80),
    min_fill: Optional[float] = Query(default=None, ge=0.0, le=100.0),
    urgent_only: bool = Query(default=False),
    db: Session = Depends(get_db),
) -> PaginatedBinsResponse:
    """List waste bins with search, filtering, and pagination."""
    stmt = select(WasteBin)
    count_stmt = select(func.count(WasteBin.id))

    if q:
        pattern = f"%{q.strip()}%"
        cond = or_(WasteBin.bin_code.ilike(pattern), WasteBin.name.ilike(pattern))
        stmt = stmt.where(cond)
        count_stmt = count_stmt.where(cond)
    if zone:
        stmt = stmt.where(WasteBin.zone == zone)
        count_stmt = count_stmt.where(WasteBin.zone == zone)
    if min_fill is not None:
        stmt = stmt.where(WasteBin.current_fill_level >= min_fill)
        count_stmt = count_stmt.where(WasteBin.current_fill_level >= min_fill)
    if urgent_only:
        stmt = stmt.where(WasteBin.current_fill_level >= URGENT_FILL_THRESHOLD)
        count_stmt = count_stmt.where(WasteBin.current_fill_level >= URGENT_FILL_THRESHOLD)

    total = db.execute(count_stmt).scalar_one()
    bins = list(
        db.execute(
            stmt.order_by(desc(WasteBin.current_fill_level), WasteBin.id).offset(skip).limit(limit)
        ).scalars()
    )

    items: list[WasteBinOut] = []
    for b in bins:
        latest_pred = db.execute(
            select(Prediction.predicted_time_until_full_hours)
            .where(Prediction.bin_id == b.id)
            .order_by(desc(Prediction.prediction_timestamp))
            .limit(1)
        ).scalar_one_or_none()
        items.append(_to_bin_out(b, latest_pred))

    return PaginatedBinsResponse(items=items, total=total, skip=skip, limit=limit)


@router.get("/{bin_id}", response_model=WasteBinDetailOut)
def get_bin(bin_id: int, db: Session = Depends(get_db)) -> WasteBinDetailOut:
    """Get a single waste bin with its recent fill-level readings."""
    bin_obj = db.get(WasteBin, bin_id)
    if bin_obj is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Waste bin not found.")

    readings = list(
        db.execute(
            select(BinReading)
            .where(BinReading.bin_id == bin_id)
            .order_by(desc(BinReading.reading_timestamp))
            .limit(20)
        ).scalars()
    )
    latest_pred = db.execute(
        select(Prediction.predicted_time_until_full_hours)
        .where(Prediction.bin_id == bin_id)
        .order_by(desc(Prediction.prediction_timestamp))
        .limit(1)
    ).scalar_one_or_none()

    base = _to_bin_out(bin_obj, latest_pred)
    return WasteBinDetailOut(
        **base.model_dump(),
        recent_readings=[BinReadingOut.model_validate(r) for r in readings],
    )


@router.post("", response_model=WasteBinOut, status_code=status.HTTP_201_CREATED)
def create_bin(payload: WasteBinCreate, db: Session = Depends(get_db)) -> WasteBinOut:
    """Register a new waste bin and record its initial fill reading."""
    bin_obj = WasteBin(**payload.model_dump())
    db.add(bin_obj)
    try:
        db.flush()
        db.add(
            BinReading(
                bin_id=bin_obj.id,
                observed_fill_level=bin_obj.current_fill_level,
                reading_timestamp=datetime.now(timezone.utc),
                source="simulated" if bin_obj.is_simulated else "manual",
            )
        )
        db.commit()
        db.refresh(bin_obj)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"A bin with bin_code '{payload.bin_code}' already exists.",
        )

    return _to_bin_out(bin_obj)


@router.patch("/{bin_id}", response_model=WasteBinOut)
def update_bin(
    bin_id: int, payload: WasteBinUpdate, db: Session = Depends(get_db)
) -> WasteBinOut:
    """Update waste bin attributes and log a new reading if fill level changed."""
    bin_obj = db.get(WasteBin, bin_id)
    if bin_obj is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Waste bin not found.")

    update_data = payload.model_dump(exclude_unset=True)
    fill_changed = (
        "current_fill_level" in update_data
        and update_data["current_fill_level"] != bin_obj.current_fill_level
    )
    for key, value in update_data.items():
        setattr(bin_obj, key, value)

    if fill_changed:
        db.add(
            BinReading(
                bin_id=bin_obj.id,
                observed_fill_level=bin_obj.current_fill_level,
                reading_timestamp=datetime.now(timezone.utc),
                source="manual",
            )
        )

    db.commit()
    db.refresh(bin_obj)
    return _to_bin_out(bin_obj)


@router.delete("/{bin_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_bin(bin_id: int, db: Session = Depends(get_db)) -> None:
    """Delete a waste bin and its associated readings/predictions."""
    bin_obj = db.get(WasteBin, bin_id)
    if bin_obj is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Waste bin not found.")
    db.delete(bin_obj)
    db.commit()
