from pathlib import Path

from fastapi.testclient import TestClient
import pytest

from app.ml.predictor import FillTimePredictor
from app.services.route_optimizer import (
    BinCandidate,
    haversine_km,
    optimize_greedy_nearest_neighbor,
)


def test_health_endpoint(client: TestClient) -> None:
    resp = client.get("/api/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert data["database"] == "connected"
    assert data["model_loaded"] is True


def test_bin_crud_and_validation(client: TestClient) -> None:
    # Create valid bin
    create_resp = client.post(
        "/api/bins",
        json={
            "bin_code": "TEST-101",
            "name": "Test Plaza Bin",
            "zone": "Central",
            "latitude": 28.63,
            "longitude": 77.22,
            "capacity_liters": 240.0,
            "current_fill_level": 65.0,
            "is_simulated": True,
        },
    )
    assert create_resp.status_code == 201
    created = create_resp.json()
    bin_id = created["id"]
    assert created["bin_code"] == "TEST-101"

    # Duplicate bin_code returns 409
    dup_resp = client.post(
        "/api/bins",
        json={
            "bin_code": "TEST-101",
            "name": "Duplicate Bin",
            "zone": "Central",
            "latitude": 28.63,
            "longitude": 77.22,
            "capacity_liters": 240.0,
            "current_fill_level": 10.0,
        },
    )
    assert dup_resp.status_code == 409

    # Update fill level
    patch_resp = client.patch(f"/api/bins/{bin_id}", json={"current_fill_level": 82.0})
    assert patch_resp.status_code == 200
    assert patch_resp.json()["current_fill_level"] == 82.0
    assert patch_resp.json()["is_urgent"] is True

    # Get bin details includes readings
    detail_resp = client.get(f"/api/bins/{bin_id}")
    assert detail_resp.status_code == 200
    assert len(detail_resp.json()["recent_readings"]) == 2

    # Delete bin
    del_resp = client.delete(f"/api/bins/{bin_id}")
    assert del_resp.status_code == 204
    assert client.get(f"/api/bins/{bin_id}").status_code == 404


def test_invalid_coordinates_and_fill_levels(client: TestClient) -> None:
    bad_lat = client.post(
        "/api/bins",
        json={
            "bin_code": "BAD-LAT",
            "name": "Bad Lat",
            "latitude": 95.0,
            "longitude": 77.2,
            "capacity_liters": 240.0,
            "current_fill_level": 50.0,
        },
    )
    assert bad_lat.status_code == 422

    bad_fill = client.post(
        "/api/bins",
        json={
            "bin_code": "BAD-FILL",
            "name": "Bad Fill",
            "latitude": 28.6,
            "longitude": 77.2,
            "capacity_liters": 240.0,
            "current_fill_level": 120.0,
        },
    )
    assert bad_fill.status_code == 422


def test_prediction_endpoint_and_validation(client: TestClient) -> None:
    bin_resp = client.post(
        "/api/bins",
        json={
            "bin_code": "PRED-01",
            "name": "Prediction Bin",
            "zone": "South",
            "latitude": 28.55,
            "longitude": 77.21,
            "capacity_liters": 240.0,
            "current_fill_level": 70.0,
        },
    )
    bin_id = bin_resp.json()["id"]

    pred_resp = client.post(
        "/api/predictions/predict",
        json={
            "bin_id": bin_id,
            "recent_generation_rate_pct_per_hour": 2.5,
            "hour_of_day": 14,
            "day_of_week": 2,
        },
    )
    assert pred_resp.status_code == 201
    data = pred_resp.json()
    assert data["predicted_time_until_full_hours"] >= 0.0
    assert data["input_snapshot"]["current_fill_level"] == 70.0

    # Missing bin returns 404
    missing_resp = client.post("/api/predictions/predict", json={"bin_id": 99999})
    assert missing_resp.status_code == 404

    # Invalid hour_of_day returns 422
    invalid_resp = client.post(
        "/api/predictions/predict",
        json={"bin_id": bin_id, "hour_of_day": 29},
    )
    assert invalid_resp.status_code == 422


def test_model_loading_and_full_capacity_policy(trained_artifact_dir: Path) -> None:
    predictor = FillTimePredictor(trained_artifact_dir)
    predictor.load()
    assert predictor.is_loaded() is True

    full_res = predictor.predict(
        current_fill_level=100.0,
        recent_generation_rate_pct_per_hour=2.0,
        capacity_liters=240.0,
        hour_of_day=10,
        day_of_week=1,
    )
    assert full_res.predicted_time_until_full_hours == 0.0
    assert full_res.policy_note is not None

    with pytest.raises(ValueError):
        predictor.predict(
            current_fill_level=-5.0,
            recent_generation_rate_pct_per_hour=2.0,
            capacity_liters=240.0,
            hour_of_day=10,
            day_of_week=1,
        )


def test_haversine_and_route_ordering() -> None:
    # Same point distance is 0
    assert haversine_km(28.6, 77.2, 28.6, 77.2) == 0.0

    candidates = [
        BinCandidate(1, "B1", "Far Bin", "South", 28.50, 77.20, 240.0, 80.0),
        BinCandidate(2, "B2", "Near Bin", "Central", 28.63, 77.21, 240.0, 85.0),
        BinCandidate(3, "B3", "Mid Bin", "Central", 28.58, 77.21, 240.0, 90.0),
    ]
    result = optimize_greedy_nearest_neighbor(
        depot_name="Depot",
        depot_latitude=28.6289,
        depot_longitude=77.2065,
        candidates=candidates,
        only_urgent=True,
    )
    assert [s.bin_code for s in result.stops] == ["B2", "B3", "B1"]
    assert result.estimated_distance_km > 0.0
    assert result.estimated_distance_km <= result.baseline_distance_km


def test_empty_bin_route_handling(client: TestClient) -> None:
    resp = client.post(
        "/api/routes/optimize",
        json={
            "depot_name": "Empty Test Depot",
            "depot_latitude": 28.62,
            "depot_longitude": 77.20,
            "only_urgent": True,
        },
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["stops"] == []
    assert data["estimated_distance_km"] == 0.0
