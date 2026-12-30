"""Greedy Nearest-Neighbor route optimization engine with Haversine distance.

Note: Greedy Nearest-Neighbor is a fast, transparent heuristic and does not
guarantee the globally optimal Traveling Salesman route. When OSRM is not
enabled, distances represent straight-line Haversine distances and travel times
use a configurable assumed average urban speed.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import math
from typing import Optional


EARTH_RADIUS_KM = 6371.0


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Compute great-circle distance in kilometers between two WGS84 coordinates."""
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lon2 - lon1)

    a = (
        math.sin(d_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2.0) ** 2
    )
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
    return EARTH_RADIUS_KM * c


@dataclass
class BinCandidate:
    id: int
    bin_code: str
    name: str
    zone: str
    latitude: float
    longitude: float
    capacity_liters: float
    current_fill_level: float
    predicted_time_until_full_hours: Optional[float] = None

    @property
    def estimated_load_liters(self) -> float:
        return self.capacity_liters * (self.current_fill_level / 100.0)


@dataclass
class OptimizedStop:
    stop_sequence: int
    bin_id: int
    bin_code: str
    name: str
    zone: str
    latitude: float
    longitude: float
    current_fill_level: float
    is_urgent: bool
    distance_from_prev_km: float
    cumulative_distance_km: float
    estimated_arrival_minutes: float


@dataclass
class RouteOptimizationResult:
    depot_name: str
    depot_latitude: float
    depot_longitude: float
    stops: list[OptimizedStop] = field(default_factory=list)
    estimated_distance_km: float = 0.0
    estimated_duration_minutes: float = 0.0
    baseline_distance_km: float = 0.0
    baseline_duration_minutes: float = 0.0
    distance_saved_km: float = 0.0
    distance_saved_pct: float = 0.0
    routing_mode: str = "haversine_greedy"
    geometry_coordinates: list[list[float]] = field(default_factory=list)  # [[lat, lon], ...]
    assumptions: str = ""


def is_bin_urgent(
    candidate: BinCandidate,
    urgency_fill_threshold: float,
    urgency_hours_threshold: float,
) -> bool:
    if candidate.current_fill_level >= urgency_fill_threshold:
        return True
    if (
        candidate.predicted_time_until_full_hours is not None
        and candidate.predicted_time_until_full_hours <= urgency_hours_threshold
    ):
        return True
    return False


def _compute_sequence_metrics(
    depot_lat: float,
    depot_lon: float,
    ordered_bins: list[BinCandidate],
    travel_speed_kmh: float,
    service_time_minutes: float,
) -> tuple[float, float]:
    """Compute total Haversine distance (km) and total duration (min) for an ordered list."""
    if not ordered_bins:
        return 0.0, 0.0

    total_km = 0.0
    curr_lat, curr_lon = depot_lat, depot_lon
    for b in ordered_bins:
        total_km += haversine_km(curr_lat, curr_lon, b.latitude, b.longitude)
        curr_lat, curr_lon = b.latitude, b.longitude

    travel_minutes = (total_km / max(travel_speed_kmh, 1.0)) * 60.0
    total_minutes = travel_minutes + len(ordered_bins) * max(service_time_minutes, 0.0)
    return round(total_km, 3), round(total_minutes, 2)


def optimize_greedy_nearest_neighbor(
    *,
    depot_name: str,
    depot_latitude: float,
    depot_longitude: float,
    candidates: list[BinCandidate],
    only_urgent: bool = False,
    prioritize_urgent: bool = True,
    urgency_fill_threshold: float = 75.0,
    urgency_hours_threshold: float = 12.0,
    max_stops: Optional[int] = None,
    vehicle_capacity_liters: Optional[float] = None,
    travel_speed_kmh: float = 25.0,
    service_time_minutes: float = 4.0,
) -> RouteOptimizationResult:
    """Select eligible bins and order stops using Greedy Nearest-Neighbor."""
    if travel_speed_kmh <= 0:
        raise ValueError("travel_speed_kmh must be positive.")
    if service_time_minutes < 0:
        raise ValueError("service_time_minutes cannot be negative.")
    if max_stops is not None and max_stops < 1:
        raise ValueError("max_stops must be at least 1 when provided.")
    if vehicle_capacity_liters is not None and vehicle_capacity_liters <= 0:
        raise ValueError("vehicle_capacity_liters must be positive when provided.")

    urgent_flags: dict[int, bool] = {
        c.id: is_bin_urgent(c, urgency_fill_threshold, urgency_hours_threshold)
        for c in candidates
    }

    eligible = [
        c for c in candidates if (not only_urgent or urgent_flags[c.id])
    ]

    if not eligible:
        return RouteOptimizationResult(
            depot_name=depot_name,
            depot_latitude=depot_latitude,
            depot_longitude=depot_longitude,
            stops=[],
            geometry_coordinates=[[depot_latitude, depot_longitude]],
            assumptions=(
                "No eligible bins matched the selected criteria. "
                f"(only_urgent={only_urgent}, fill_threshold={urgency_fill_threshold}%)"
            ),
        )

    # Greedy nearest-neighbor selection respecting capacity and max_stops
    remaining = list(eligible)
    selected_ordered: list[BinCandidate] = []
    curr_lat, curr_lon = depot_latitude, depot_longitude
    used_capacity = 0.0

    while remaining:
        if max_stops is not None and len(selected_ordered) >= max_stops:
            break

        # Filter by remaining vehicle capacity if configured
        if vehicle_capacity_liters is not None:
            fitting = [
                c
                for c in remaining
                if used_capacity + c.estimated_load_liters <= vehicle_capacity_liters
            ]
            if not fitting:
                break
        else:
            fitting = remaining

        if prioritize_urgent:
            urgent_pool = [c for c in fitting if urgent_flags[c.id]]
            pool = urgent_pool if urgent_pool else fitting
        else:
            pool = fitting

        next_bin = min(
            pool,
            key=lambda c: haversine_km(curr_lat, curr_lon, c.latitude, c.longitude),
        )
        selected_ordered.append(next_bin)
        used_capacity += next_bin.estimated_load_liters
        remaining.remove(next_bin)
        curr_lat, curr_lon = next_bin.latitude, next_bin.longitude

    # Build stop details
    stops: list[OptimizedStop] = []
    geometry: list[list[float]] = [[depot_latitude, depot_longitude]]
    cum_km = 0.0
    curr_lat, curr_lon = depot_latitude, depot_longitude

    for seq, b in enumerate(selected_ordered, start=1):
        leg_km = haversine_km(curr_lat, curr_lon, b.latitude, b.longitude)
        cum_km += leg_km
        travel_min = (cum_km / travel_speed_kmh) * 60.0
        arrival_min = travel_min + (seq - 1) * service_time_minutes

        stops.append(
            OptimizedStop(
                stop_sequence=seq,
                bin_id=b.id,
                bin_code=b.bin_code,
                name=b.name,
                zone=b.zone,
                latitude=b.latitude,
                longitude=b.longitude,
                current_fill_level=b.current_fill_level,
                is_urgent=urgent_flags[b.id],
                distance_from_prev_km=round(leg_km, 3),
                cumulative_distance_km=round(cum_km, 3),
                estimated_arrival_minutes=round(arrival_min, 2),
            )
        )
        geometry.append([b.latitude, b.longitude])
        curr_lat, curr_lon = b.latitude, b.longitude

    est_dist_km, est_dur_min = _compute_sequence_metrics(
        depot_latitude, depot_longitude, selected_ordered, travel_speed_kmh, service_time_minutes
    )

    # Baseline comparison: input-order routing over the exact same selected bins
    selected_ids = {b.id for b in selected_ordered}
    baseline_ordered = [c for c in eligible if c.id in selected_ids]
    base_dist_km, base_dur_min = _compute_sequence_metrics(
        depot_latitude, depot_longitude, baseline_ordered, travel_speed_kmh, service_time_minutes
    )

    saved_km = round(base_dist_km - est_dist_km, 3)
    saved_pct = round((saved_km / base_dist_km) * 100.0, 2) if base_dist_km > 0 else 0.0

    assumptions = (
        f"Greedy Nearest-Neighbor heuristic using straight-line Haversine distance, "
        f"assumed speed {travel_speed_kmh} km/h, and {service_time_minutes} min/stop service time. "
        f"Compared against input-order baseline over the same {len(stops)} stops."
    )

    return RouteOptimizationResult(
        depot_name=depot_name,
        depot_latitude=depot_latitude,
        depot_longitude=depot_longitude,
        stops=stops,
        estimated_distance_km=est_dist_km,
        estimated_duration_minutes=est_dur_min,
        baseline_distance_km=base_dist_km,
        baseline_duration_minutes=base_dur_min,
        distance_saved_km=saved_km,
        distance_saved_pct=saved_pct,
        routing_mode="haversine_greedy",
        geometry_coordinates=geometry,
        assumptions=assumptions,
    )
