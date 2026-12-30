from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session, joinedload

from app.core.config import get_settings
from app.db.session import get_db
from app.models.waste import CollectionRun, CollectionStop, Prediction, WasteBin
from app.schemas.waste import (
    CollectionRunOut,
    CollectionStopOut,
    PaginatedRoutesResponse,
    RouteOptimizeRequest,
)
from app.services.route_optimizer import BinCandidate, optimize_greedy_nearest_neighbor
from app.services.routing_service import enrich_route_with_osrm

router = APIRouter(prefix="/routes", tags=["routes"])


def _serialize_run(run: CollectionRun) -> CollectionRunOut:
    saved_km = round(run.baseline_distance_km - run.estimated_distance_km, 3)
    saved_pct = (
        round((saved_km / run.baseline_distance_km) * 100.0, 2)
        if run.baseline_distance_km > 0
        else 0.0
    )
    stops_out = [
        CollectionStopOut(
            id=s.id,
            bin_id=s.bin_id,
            bin_code=s.bin.bin_code,
            bin_name=s.bin.name,
            zone=s.bin.zone,
            latitude=s.bin.latitude,
            longitude=s.bin.longitude,
            current_fill_level=s.bin.current_fill_level,
            stop_sequence=s.stop_sequence,
            distance_from_prev_km=s.distance_from_prev_km,
            cumulative_distance_km=s.cumulative_distance_km,
            estimated_arrival_minutes=s.estimated_arrival_minutes,
            actual_status=s.actual_status,
        )
        for s in sorted(run.stops, key=lambda item: item.stop_sequence)
    ]
    return CollectionRunOut(
        id=run.id,
        depot_name=run.depot_name,
        depot_latitude=run.depot_latitude,
        depot_longitude=run.depot_longitude,
        created_at=run.created_at,
        status=run.status,
        routing_mode=run.routing_mode,
        estimated_distance_km=run.estimated_distance_km,
        estimated_duration_minutes=run.estimated_duration_minutes,
        baseline_distance_km=run.baseline_distance_km,
        baseline_duration_minutes=run.baseline_duration_minutes,
        distance_saved_km=saved_km,
        distance_saved_pct=saved_pct,
        route_config=run.route_config,
        route_geometry=run.route_geometry,
        summary_notes=run.summary_notes,
        stops=stops_out,
    )


@router.post("/optimize", response_model=CollectionRunOut, status_code=status.HTTP_201_CREATED)
def optimize_route(
    payload: RouteOptimizeRequest, db: Session = Depends(get_db)
) -> CollectionRunOut:
    """Generate and persist an optimized collection route from the selected depot."""
    stmt = select(WasteBin).where(WasteBin.status == "active")
    if payload.bin_ids:
        stmt = stmt.where(WasteBin.id.in_(payload.bin_ids))

    bins = list(db.execute(stmt.order_by(WasteBin.id)).scalars())

    candidates: list[BinCandidate] = []
    for b in bins:
        latest_pred = db.execute(
            select(Prediction.predicted_time_until_full_hours)
            .where(Prediction.bin_id == b.id)
            .order_by(desc(Prediction.prediction_timestamp))
            .limit(1)
        ).scalar_one_or_none()
        candidates.append(
            BinCandidate(
                id=b.id,
                bin_code=b.bin_code,
                name=b.name,
                zone=b.zone,
                latitude=b.latitude,
                longitude=b.longitude,
                capacity_liters=b.capacity_liters,
                current_fill_level=b.current_fill_level,
                predicted_time_until_full_hours=latest_pred,
            )
        )

    opt_result = optimize_greedy_nearest_neighbor(
        depot_name=payload.depot_name,
        depot_latitude=payload.depot_latitude,
        depot_longitude=payload.depot_longitude,
        candidates=candidates,
        only_urgent=payload.only_urgent,
        prioritize_urgent=payload.prioritize_urgent,
        urgency_fill_threshold=payload.urgency_fill_threshold,
        urgency_hours_threshold=payload.urgency_hours_threshold,
        max_stops=payload.max_stops,
        vehicle_capacity_liters=payload.vehicle_capacity_liters,
        travel_speed_kmh=payload.travel_speed_kmh,
        service_time_minutes=payload.service_time_minutes,
    )

    settings = get_settings()
    opt_result = enrich_route_with_osrm(
        opt_result, settings, service_time_minutes=payload.service_time_minutes
    )

    run = CollectionRun(
        depot_name=opt_result.depot_name,
        depot_latitude=opt_result.depot_latitude,
        depot_longitude=opt_result.depot_longitude,
        status="planned",
        routing_mode=opt_result.routing_mode,
        estimated_distance_km=opt_result.estimated_distance_km,
        estimated_duration_minutes=opt_result.estimated_duration_minutes,
        baseline_distance_km=opt_result.baseline_distance_km,
        baseline_duration_minutes=opt_result.baseline_duration_minutes,
        route_config=payload.model_dump(),
        route_geometry={"coordinates": opt_result.geometry_coordinates},
        summary_notes=opt_result.assumptions,
    )
    db.add(run)
    db.flush()

    for stop in opt_result.stops:
        db.add(
            CollectionStop(
                collection_run_id=run.id,
                bin_id=stop.bin_id,
                stop_sequence=stop.stop_sequence,
                distance_from_prev_km=stop.distance_from_prev_km,
                cumulative_distance_km=stop.cumulative_distance_km,
                estimated_arrival_minutes=stop.estimated_arrival_minutes,
                actual_status="pending",
            )
        )

    db.commit()
    loaded_run = db.execute(
        select(CollectionRun)
        .options(joinedload(CollectionRun.stops).joinedload(CollectionStop.bin))
        .where(CollectionRun.id == run.id)
    ).unique().scalar_one()
    return _serialize_run(loaded_run)


@router.get("", response_model=PaginatedRoutesResponse)
def list_routes(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
) -> PaginatedRoutesResponse:
    """List past collection runs with pagination."""
    total = db.execute(select(func.count(CollectionRun.id))).scalar_one()
    runs = list(
        db.execute(
            select(CollectionRun)
            .options(joinedload(CollectionRun.stops).joinedload(CollectionStop.bin))
            .order_by(desc(CollectionRun.created_at))
            .offset(skip)
            .limit(limit)
        )
        .unique()
        .scalars()
    )
    return PaginatedRoutesResponse(
        items=[_serialize_run(r) for r in runs],
        total=total,
        skip=skip,
        limit=limit,
    )


@router.get("/{route_id}", response_model=CollectionRunOut)
def get_route(route_id: int, db: Session = Depends(get_db)) -> CollectionRunOut:
    """Get full details and ordered stops for a specific collection run."""
    run = db.execute(
        select(CollectionRun)
        .options(joinedload(CollectionRun.stops).joinedload(CollectionStop.bin))
        .where(CollectionRun.id == route_id)
    ).unique().scalar_one_or_none()
    if run is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Collection route not found."
        )
    return _serialize_run(run)
