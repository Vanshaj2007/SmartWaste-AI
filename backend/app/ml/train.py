"""Reproducible ML training and evaluation pipeline for SmartWaste AI.

Trains a RandomForestRegressor to predict `time_until_full_hours` using a
group-aware train/test split (by `bin_group_id`) to prevent data leakage across
repeated observations of the same bin. Compares against a simple baseline.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, r2_score, root_mean_squared_error
from sklearn.model_selection import GroupShuffleSplit

from app.ml.generate_data import (
    FEATURE_COLUMNS,
    TARGET_COLUMN,
    generate_synthetic_dataset,
)

MODEL_VERSION = "rf-v1.0.0-synthetic"


def evaluate_predictions(y_true: np.ndarray, y_pred: np.ndarray) -> dict[str, float]:
    """Compute regression metrics on held-out test data."""
    return {
        "mae_hours": round(float(mean_absolute_error(y_true, y_pred)), 4),
        "rmse_hours": round(float(root_mean_squared_error(y_true, y_pred)), 4),
        "r2_score": round(float(r2_score(y_true, y_pred)), 4),
    }


def train_and_evaluate(
    artifact_dir: Path,
    n_bins: int = 80,
    obs_per_bin: int = 50,
    seed: int = 42,
) -> dict[str, Any]:
    """Generate synthetic data, split by bin group, train RF + baseline, and save artifacts."""
    df = generate_synthetic_dataset(
        n_bins=n_bins,
        observations_per_bin=obs_per_bin,
        seed=seed,
    )

    X = df[FEATURE_COLUMNS].copy()
    y = df[TARGET_COLUMN].to_numpy()
    groups = df["bin_group_id"].to_numpy()

    # Group-aware split prevents observations from the same bin appearing in both train and test
    splitter = GroupShuffleSplit(n_splits=1, test_size=0.2, random_state=seed)
    train_idx, test_idx = next(splitter.split(X, y, groups=groups))

    X_train, X_test = X.iloc[train_idx], X.iloc[test_idx]
    y_train, y_test = y[train_idx], y[test_idx]

    # Simple baseline: median predictor
    baseline = DummyRegressor(strategy="median")
    baseline.fit(X_train, y_train)
    baseline_preds = baseline.predict(X_test)
    baseline_metrics = evaluate_predictions(y_test, baseline_preds)

    # Primary model: RandomForestRegressor
    rf_model = RandomForestRegressor(
        n_estimators=150,
        max_depth=14,
        min_samples_leaf=3,
        random_state=seed,
        n_jobs=-1,
    )
    rf_model.fit(X_train, y_train)
    rf_preds = np.clip(rf_model.predict(X_test), 0.0, 720.0)
    rf_metrics = evaluate_predictions(y_test, rf_preds)

    artifact_dir.mkdir(parents=True, exist_ok=True)
    model_path = artifact_dir / "fill_time_rf_model.joblib"
    metadata_path = artifact_dir / "model_metadata.json"
    dataset_path = artifact_dir / "synthetic_waste_data.csv"

    joblib.dump(rf_model, model_path)
    df.to_csv(dataset_path, index=False)

    feature_importances = {
        feat: round(float(imp), 4)
        for feat, imp in zip(FEATURE_COLUMNS, rf_model.feature_importances_)
    }

    metadata: dict[str, Any] = {
        "model_version": MODEL_VERSION,
        "algorithm": "RandomForestRegressor",
        "target": TARGET_COLUMN,
        "features": FEATURE_COLUMNS,
        "trained_at_utc": datetime.now(timezone.utc).isoformat(),
        "random_seed": seed,
        "dataset_type": "synthetic",
        "dataset_rows": int(len(df)),
        "train_rows": int(len(X_train)),
        "test_rows": int(len(X_test)),
        "split_strategy": "GroupShuffleSplit(test_size=0.2, group=bin_group_id)",
        "metrics": rf_metrics,
        "baseline_model": "DummyRegressor(strategy='median')",
        "baseline_metrics": baseline_metrics,
        "feature_importances": feature_importances,
        "disclaimer": (
            "Evaluated on held-out synthetic data only. Real-world municipal sensor "
            "records are required to establish operational accuracy."
        ),
    }

    with metadata_path.open("w", encoding="utf-8") as f:
        json.dump(metadata, f, indent=2)

    return metadata


def main() -> None:
    parser = argparse.ArgumentParser(description="Train SmartWaste AI RandomForest model.")
    parser.add_argument("--artifact-dir", type=Path, default=Path("app/ml/artifacts"))
    parser.add_argument("--n-bins", type=int, default=80)
    parser.add_argument("--obs-per-bin", type=int, default=50)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    metadata = train_and_evaluate(
        artifact_dir=args.artifact_dir,
        n_bins=args.n_bins,
        obs_per_bin=args.obs_per_bin,
        seed=args.seed,
    )
    print(json.dumps(metadata, indent=2))


if __name__ == "__main__":
    main()
