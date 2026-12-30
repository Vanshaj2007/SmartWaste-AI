from datetime import date, datetime, timezone
from typing import Any, Optional

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class WasteBin(Base):
    """Represents a physical or simulated municipal waste bin."""

    __tablename__ = "waste_bins"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    bin_code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    zone: Mapped[str] = mapped_column(String(80), nullable=False, default="Central")
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    capacity_liters: Mapped[float] = mapped_column(Float, nullable=False, default=240.0)
    current_fill_level: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    installation_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="active")
    is_simulated: Mapped[bool] = mapped_column(default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    readings: Mapped[list["BinReading"]] = relationship(
        "BinReading", back_populates="bin", cascade="all, delete-orphan"
    )
    predictions: Mapped[list["Prediction"]] = relationship(
        "Prediction", back_populates="bin", cascade="all, delete-orphan"
    )
    collection_stops: Mapped[list["CollectionStop"]] = relationship(
        "CollectionStop", back_populates="bin", cascade="all, delete-orphan"
    )

    __table_args__ = (
        CheckConstraint("latitude >= -90.0 AND latitude <= 90.0", name="ck_waste_bins_lat"),
        CheckConstraint("longitude >= -180.0 AND longitude <= 180.0", name="ck_waste_bins_lon"),
        CheckConstraint("capacity_liters > 0.0", name="ck_waste_bins_capacity"),
        CheckConstraint(
            "current_fill_level >= 0.0 AND current_fill_level <= 100.0",
            name="ck_waste_bins_fill_level",
        ),
        Index("ix_waste_bins_zone_fill", "zone", "current_fill_level"),
    )


class BinReading(Base):
    """Historical or simulated fill-level observation for a waste bin."""

    __tablename__ = "bin_readings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    bin_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("waste_bins.id", ondelete="CASCADE"), nullable=False, index=True
    )
    observed_fill_level: Mapped[float] = mapped_column(Float, nullable=False)
    reading_timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False, index=True
    )
    source: Mapped[str] = mapped_column(String(32), nullable=False, default="simulated")

    bin: Mapped["WasteBin"] = relationship("WasteBin", back_populates="readings")

    __table_args__ = (
        CheckConstraint(
            "observed_fill_level >= 0.0 AND observed_fill_level <= 100.0",
            name="ck_bin_readings_fill_level",
        ),
        Index("ix_bin_readings_bin_time", "bin_id", "reading_timestamp"),
    )


class Prediction(Base):
    """Model prediction of hours remaining until a bin reaches capacity."""

    __tablename__ = "predictions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    bin_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("waste_bins.id", ondelete="CASCADE"), nullable=False, index=True
    )
    predicted_time_until_full_hours: Mapped[float] = mapped_column(Float, nullable=False)
    prediction_timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False, index=True
    )
    model_version: Mapped[str] = mapped_column(String(64), nullable=False)
    input_snapshot: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    policy_note: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    bin: Mapped["WasteBin"] = relationship("WasteBin", back_populates="predictions")

    __table_args__ = (
        CheckConstraint(
            "predicted_time_until_full_hours >= 0.0",
            name="ck_predictions_non_negative_hours",
        ),
        Index("ix_predictions_bin_time", "bin_id", "prediction_timestamp"),
    )


class CollectionRun(Base):
    """A generated or executed waste collection route from a depot."""

    __tablename__ = "collection_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    depot_name: Mapped[str] = mapped_column(String(120), nullable=False)
    depot_latitude: Mapped[float] = mapped_column(Float, nullable=False)
    depot_longitude: Mapped[float] = mapped_column(Float, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False, index=True
    )
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="planned")
    routing_mode: Mapped[str] = mapped_column(String(32), nullable=False, default="haversine_greedy")
    estimated_distance_km: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    estimated_duration_minutes: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    baseline_distance_km: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    baseline_duration_minutes: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    route_config: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    route_geometry: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON, nullable=True)
    summary_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    stops: Mapped[list["CollectionStop"]] = relationship(
        "CollectionStop",
        back_populates="collection_run",
        cascade="all, delete-orphan",
        order_by="CollectionStop.stop_sequence",
    )

    __table_args__ = (
        CheckConstraint("depot_latitude >= -90.0 AND depot_latitude <= 90.0", name="ck_runs_lat"),
        CheckConstraint("depot_longitude >= -180.0 AND depot_longitude <= 180.0", name="ck_runs_lon"),
        CheckConstraint("estimated_distance_km >= 0.0", name="ck_runs_est_dist"),
        CheckConstraint("estimated_duration_minutes >= 0.0", name="ck_runs_est_dur"),
    )


class CollectionStop(Base):
    """An ordered stop within a waste collection run."""

    __tablename__ = "collection_stops"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    collection_run_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("collection_runs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    bin_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("waste_bins.id", ondelete="CASCADE"), nullable=False, index=True
    )
    stop_sequence: Mapped[int] = mapped_column(Integer, nullable=False)
    distance_from_prev_km: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    cumulative_distance_km: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    estimated_arrival_minutes: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    actual_status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")
    collected_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    collection_run: Mapped["CollectionRun"] = relationship("CollectionRun", back_populates="stops")
    bin: Mapped["WasteBin"] = relationship("WasteBin", back_populates="collection_stops")

    __table_args__ = (
        UniqueConstraint("collection_run_id", "stop_sequence", name="uq_run_stop_sequence"),
        CheckConstraint("stop_sequence >= 1", name="ck_stops_sequence_positive"),
    )
