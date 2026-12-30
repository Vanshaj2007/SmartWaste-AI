from datetime import date, datetime
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, Field


# --- Health ---
class HealthResponse(BaseModel):
    status: str
    database: str
    model_loaded: bool
    model_version: Optional[str] = None
    using_simulated_data: bool
    timestamp: datetime


# --- Waste Bins ---
class WasteBinBase(BaseModel):
    bin_code: str = Field(..., min_length=2, max_length=64)
    name: str = Field(..., min_length=2, max_length=120)
    zone: str = Field(default="Central", min_length=1, max_length=80)
    latitude: float = Field(..., ge=-90.0, le=90.0)
    longitude: float = Field(..., ge=-180.0, le=180.0)
    capacity_liters: float = Field(default=240.0, gt=0.0, le=10000.0)
    current_fill_level: float = Field(default=0.0, ge=0.0, le=100.0)
    installation_date: Optional[date] = None
    status: str = Field(default="active", pattern="^(active|maintenance|inactive)$")
    is_simulated: bool = True


class WasteBinCreate(WasteBinBase):
    pass


class WasteBinUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    zone: Optional[str] = Field(default=None, min_length=1, max_length=80)
    latitude: Optional[float] = Field(default=None, ge=-90.0, le=90.0)
    longitude: Optional[float] = Field(default=None, ge=-180.0, le=180.0)
    capacity_liters: Optional[float] = Field(default=None, gt=0.0, le=10000.0)
    current_fill_level: Optional[float] = Field(default=None, ge=0.0, le=100.0)
    status: Optional[str] = Field(default=None, pattern="^(active|maintenance|inactive)$")


class BinReadingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    bin_id: int
    observed_fill_level: float
    reading_timestamp: datetime
    source: str


class WasteBinOut(WasteBinBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime
    updated_at: datetime
    is_urgent: bool = False
    latest_predicted_hours: Optional[float] = None


class WasteBinDetailOut(WasteBinOut):
    recent_readings: list[BinReadingOut] = []


class PaginatedBinsResponse(BaseModel):
    items: list[WasteBinOut]
    total: int
    skip: int
    limit: int


# --- Predictions ---
class PredictionRequest(BaseModel):
    bin_id: int = Field(..., ge=1)
    recent_generation_rate_pct_per_hour: Optional[float] = Field(default=None, ge=0.0, le=50.0)
    hour_of_day: Optional[int] = Field(default=None, ge=0, le=23)
    day_of_week: Optional[int] = Field(default=None, ge=0, le=6)
    prev_fill_level_4h: Optional[float] = Field(default=None, ge=0.0, le=100.0)


class PredictionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    bin_id: int
    bin_code: Optional[str] = None
    bin_name: Optional[str] = None
    predicted_time_until_full_hours: float
    prediction_timestamp: datetime
    model_version: str
    input_snapshot: dict[str, Any]
    policy_note: Optional[str] = None


class PaginatedPredictionsResponse(BaseModel):
    items: list[PredictionOut]
    total: int
    skip: int
    limit: int


# --- Route Optimization ---
class RouteOptimizeRequest(BaseModel):
    depot_name: str = Field(default="Central Municipal Depot", min_length=2, max_length=120)
    depot_latitude: float = Field(default=28.6289, ge=-90.0, le=90.0)
    depot_longitude: float = Field(default=77.2065, ge=-180.0, le=180.0)
    bin_ids: Optional[list[int]] = None
    only_urgent: bool = False
    prioritize_urgent: bool = True
    urgency_fill_threshold: float = Field(default=75.0, ge=0.0, le=100.0)
    urgency_hours_threshold: float = Field(default=12.0, ge=0.0, le=240.0)
    max_stops: Optional[int] = Field(default=None, ge=1, le=200)
    vehicle_capacity_liters: Optional[float] = Field(default=None, gt=0.0, le=100000.0)
    travel_speed_kmh: float = Field(default=25.0, gt=0.0, le=120.0)
    service_time_minutes: float = Field(default=4.0, ge=0.0, le=60.0)


class CollectionStopOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    bin_id: int
    bin_code: str
    bin_name: str
    zone: str
    latitude: float
    longitude: float
    current_fill_level: float
    stop_sequence: int
    distance_from_prev_km: float
    cumulative_distance_km: float
    estimated_arrival_minutes: Optional[float] = None
    actual_status: str


class CollectionRunOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    depot_name: str
    depot_latitude: float
    depot_longitude: float
    created_at: datetime
    status: str
    routing_mode: str
    estimated_distance_km: float
    estimated_duration_minutes: float
    baseline_distance_km: float
    baseline_duration_minutes: float
    distance_saved_km: float = 0.0
    distance_saved_pct: float = 0.0
    route_config: dict[str, Any]
    route_geometry: Optional[dict[str, Any]] = None
    summary_notes: Optional[str] = None
    stops: list[CollectionStopOut] = []


class PaginatedRoutesResponse(BaseModel):
    items: list[CollectionRunOut]
    total: int
    skip: int
    limit: int


# --- Analytics ---
class FillDistributionBucket(BaseModel):
    range_label: str
    count: int


class AnalyticsSummaryResponse(BaseModel):
    total_bins: int
    active_bins: int
    urgent_bins: int
    average_fill_level: float
    total_predictions: int
    total_collection_runs: int
    using_simulated_data: bool
    latest_route: Optional[CollectionRunOut] = None
    fill_distribution: list[FillDistributionBucket]
    recent_readings: list[BinReadingOut]
    model_metadata: Optional[dict[str, Any]] = None
