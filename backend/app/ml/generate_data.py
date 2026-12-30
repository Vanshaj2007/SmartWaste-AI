"""Synthetic dataset generator for SmartWaste AI.

Generates simulated municipal waste-bin time-series observations with documented
assumptions for training and evaluating the `time_until_full_hours` model.

NOTE: This dataset is purely synthetic and does NOT represent real municipal
sensor measurements. Real-world deployment requires historical sensor records.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd


FEATURE_COLUMNS = [
    "current_fill_level",
    "recent_generation_rate_pct_per_hour",
    "capacity_liters",
    "hour_of_day",
    "day_of_week",
    "is_weekend",
    "prev_fill_level_4h",
]
TARGET_COLUMN = "time_until_full_hours"


def generate_synthetic_dataset(
    n_bins: int = 80,
    observations_per_bin: int = 50,
    seed: int = 42,
) -> pd.DataFrame:
    """Generate a synthetic dataset of waste-bin fill observations.

    Assumptions:
    - Bins have capacities of 240L, 360L, or 480L.
    - Base generation rate depends on bin capacity and zone activity factor.
    - Diurnal multiplier peaks during daytime/evening (08:00-21:00) and drops at night.
    - Weekend multiplier adds modest extra load for commercial/recreation bins.
    - `time_until_full_hours` is computed from remaining capacity divided by the
      effective forward generation rate, with realistic observation noise.
    """
    rng = np.random.default_rng(seed)
    rows: list[dict[str, float | int]] = []

    capacities = np.array([240.0, 360.0, 480.0])

    for bin_idx in range(n_bins):
        capacity = float(rng.choice(capacities, p=[0.5, 0.35, 0.15]))
        # Base fill rate in % per hour (smaller bins fill faster percentage-wise)
        base_rate_pct = rng.uniform(1.0, 3.8) * (240.0 / capacity) ** 0.45
        weekend_affinity = rng.uniform(0.95, 1.30)

        for _ in range(observations_per_bin):
            hour_of_day = int(rng.integers(0, 24))
            day_of_week = int(rng.integers(0, 7))
            is_weekend = 1 if day_of_week >= 5 else 0

            # Diurnal pattern: higher waste generation during 8am-9pm
            diurnal = 1.0 + 0.35 * np.sin((hour_of_day - 6) * np.pi / 12.0)
            diurnal = float(np.clip(diurnal, 0.45, 1.40))
            wk_mult = weekend_affinity if is_weekend else 1.0

            current_fill = float(np.round(rng.uniform(5.0, 99.5), 2))

            # Recent 4-hour generation rate (%/hr) with measurement noise
            true_rate = base_rate_pct * diurnal * wk_mult
            recent_rate = float(
                np.round(np.clip(true_rate + rng.normal(0.0, 0.25), 0.15, 12.0), 3)
            )

            # Previous fill level 4 hours ago, respecting physical bounds [0, current_fill]
            prev_fill_4h = float(
                np.round(np.clip(current_fill - recent_rate * 4.0 + rng.normal(0.0, 0.8), 0.0, current_fill), 2)
            )

            # Expected forward rate blends recent rate and bin's underlying rate
            forward_rate = 0.65 * recent_rate + 0.35 * true_rate
            remaining_pct = max(0.0, 100.0 - current_fill)
            raw_hours = remaining_pct / max(forward_rate, 0.15)
            noisy_hours = raw_hours * float(rng.uniform(0.90, 1.12)) + float(rng.normal(0.0, 0.6))
            time_until_full = float(np.round(np.clip(noisy_hours, 0.0, 240.0), 2))

            rows.append(
                {
                    "bin_group_id": bin_idx,
                    "current_fill_level": current_fill,
                    "recent_generation_rate_pct_per_hour": recent_rate,
                    "capacity_liters": capacity,
                    "hour_of_day": hour_of_day,
                    "day_of_week": day_of_week,
                    "is_weekend": is_weekend,
                    "prev_fill_level_4h": prev_fill_4h,
                    "time_until_full_hours": time_until_full,
                }
            )

    df = pd.DataFrame(rows)
    # Physical limit validation
    df = df[
        (df["current_fill_level"] >= 0.0)
        & (df["current_fill_level"] <= 100.0)
        & (df["capacity_liters"] > 0.0)
        & (df["time_until_full_hours"] >= 0.0)
    ].reset_index(drop=True)
    return df


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate synthetic SmartWaste AI dataset.")
    parser.add_argument("--n-bins", type=int, default=80)
    parser.add_argument("--obs-per-bin", type=int, default=50)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("app/ml/artifacts/synthetic_waste_data.csv"),
    )
    args = parser.parse_args()

    df = generate_synthetic_dataset(
        n_bins=args.n_bins,
        observations_per_bin=args.obs_per_bin,
        seed=args.seed,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(args.output, index=False)
    print(f"Generated {len(df)} synthetic rows -> {args.output}")


if __name__ == "__main__":
    main()
