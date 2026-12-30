"""Seed script for SmartWaste AI.

Creates clearly labelled simulated waste bins, historical readings, and initial
sample records for local development and demonstration.
"""

from datetime import date, datetime, timedelta, timezone
import random

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import SessionLocal
from app.models.waste import BinReading, WasteBin


SIMULATED_BINS = [
    ("BIN-001", "Connaught Place North", "Central", 28.6328, 77.2197, 240.0, 88.5),
    ("BIN-002", "Janpath Market Gate", "Central", 28.6266, 77.2189, 240.0, 79.0),
    ("BIN-003", "India Gate Lawn East", "Central", 28.6129, 77.2295, 360.0, 92.0),
    ("BIN-004", "Mandi House Metro", "Central", 28.6256, 77.2342, 240.0, 64.5),
    ("BIN-005", "Karol Bagh Main Market", "West", 28.6519, 77.1909, 360.0, 84.0),
    ("BIN-006", "Rajendra Place Plaza", "West", 28.6425, 77.1783, 240.0, 41.0),
    ("BIN-007", "Patel Nagar Block B", "West", 28.6502, 77.1674, 240.0, 55.5),
    ("BIN-008", "Lajpat Nagar Central", "South", 28.5677, 77.2433, 360.0, 95.0),
    ("BIN-009", "South Extension Part 1", "South", 28.5786, 77.2219, 240.0, 73.0),
    ("BIN-010", "Hauz Khas Village Entry", "South", 28.5535, 77.1945, 240.0, 68.0),
    ("BIN-011", "Nehru Place Tech Hub", "South", 28.5492, 77.2511, 480.0, 81.5),
    ("BIN-012", "Saket District Centre", "South", 28.5286, 77.2193, 360.0, 36.0),
    ("BIN-013", "Civil Lines Transit", "North", 28.6768, 77.2250, 240.0, 52.0),
    ("BIN-014", "Kamla Nagar Market", "North", 28.6815, 77.2044, 360.0, 86.0),
    ("BIN-015", "Model Town Sector 2", "North", 28.7024, 77.1932, 240.0, 29.5),
    ("BIN-016", "Laxmi Nagar Metro", "East", 28.6305, 77.2775, 360.0, 90.0),
    ("BIN-017", "Preet Vihar Commercial", "East", 28.6414, 77.2955, 240.0, 61.0),
    ("BIN-018", "Mayur Vihar Phase 1", "East", 28.6095, 77.2943, 240.0, 44.5),
]


def seed_database(db: Session, random_seed: int = 42) -> dict[str, int]:
    """Insert simulated bins and 24-hour historical readings if not already present."""
    rng = random.Random(random_seed)
    now = datetime.now(timezone.utc)
    bins_created = 0
    readings_created = 0

    for idx, (code, name, zone, lat, lon, cap, current_fill) in enumerate(SIMULATED_BINS):
        existing = db.execute(
            select(WasteBin).where(WasteBin.bin_code == code)
        ).scalar_one_or_none()
        if existing is not None:
            continue

        bin_obj = WasteBin(
            bin_code=code,
            name=name,
            zone=zone,
            latitude=lat,
            longitude=lon,
            capacity_liters=cap,
            current_fill_level=current_fill,
            installation_date=date(2025, 1, 15) + timedelta(days=idx * 5),
            status="active",
            is_simulated=True,
        )
        db.add(bin_obj)
        db.flush()
        bins_created += 1

        # Generate 6 historical simulated readings over the past 24 hours
        base_fill = max(5.0, current_fill - rng.uniform(18.0, 35.0))
        step = (current_fill - base_fill) / 5.0
        for h_idx in range(6):
            ts = now - timedelta(hours=(5 - h_idx) * 4)
            noise = rng.uniform(-1.2, 1.2) if h_idx < 5 else 0.0
            level = min(100.0, max(0.0, round(base_fill + step * h_idx + noise, 2)))
            if h_idx == 5:
                level = current_fill
            db.add(
                BinReading(
                    bin_id=bin_obj.id,
                    observed_fill_level=level,
                    reading_timestamp=ts,
                    source="simulated",
                )
            )
            readings_created += 1

    db.commit()
    return {"bins_created": bins_created, "readings_created": readings_created}


def main() -> None:
    with SessionLocal() as db:
        result = seed_database(db)
        print(
            f"Seed complete (simulated data): "
            f"{result['bins_created']} bins created, "
            f"{result['readings_created']} readings created."
        )


if __name__ == "__main__":
    main()
