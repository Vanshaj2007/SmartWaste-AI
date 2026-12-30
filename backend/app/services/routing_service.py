"""Optional OSRM road-network routing integration with graceful Haversine fallback."""

from __future__ import annotations

import logging
from typing import Optional

import httpx

from app.core.config import Settings
from app.services.route_optimizer import RouteOptimizationResult

logger = logging.getLogger(__name__)


def enrich_route_with_osrm(
    result: RouteOptimizationResult,
    settings: Settings,
    service_time_minutes: float,
) -> RouteOptimizationResult:
    """Attempt to fetch road-network geometry and metrics from OSRM.

    Falls back silently to the existing Haversine geometry and estimates if OSRM
    is disabled, unconfigured, times out, or returns an error.
    """
    if not settings.OSRM_ENABLED or not settings.OSRM_BASE_URL.strip() or not result.stops:
        return result

    coords = [(result.depot_longitude, result.depot_latitude)] + [
        (stop.longitude, stop.latitude) for stop in result.stops
    ]
    coord_str = ";".join(f"{lon},{lat}" for lon, lat in coords)
    base_url = settings.OSRM_BASE_URL.rstrip("/")
    url = f"{base_url}/route/v1/driving/{coord_str}"

    try:
        with httpx.Client(timeout=settings.OSRM_TIMEOUT_SECONDS) as client:
            resp = client.get(url, params={"overview": "full", "geometries": "geojson"})
            resp.raise_for_status()
            payload = resp.json()

        routes = payload.get("routes") or []
        if not routes:
            logger.warning("OSRM returned no routes; using Haversine fallback.")
            return result

        primary = routes[0]
        road_dist_km = round(float(primary["distance"]) / 1000.0, 3)
        road_drive_min = float(primary["duration"]) / 60.0
        total_min = round(road_drive_min + len(result.stops) * service_time_minutes, 2)

        geojson_coords: Optional[list[list[float]]] = (primary.get("geometry") or {}).get(
            "coordinates"
        )
        if geojson_coords:
            # Convert GeoJSON [lon, lat] -> Leaflet [lat, lon]
            result.geometry_coordinates = [[lat, lon] for lon, lat in geojson_coords]

        result.estimated_distance_km = road_dist_km
        result.estimated_duration_minutes = total_min
        result.routing_mode = "osrm_road_network"
        result.assumptions += " Road-network geometry and travel duration provided by OSRM."
        return result
    except Exception as exc:
        logger.warning("OSRM request failed (%s); falling back to Haversine estimates.", exc)
        result.assumptions += " OSRM unavailable; fell back to Haversine estimates."
        return result
