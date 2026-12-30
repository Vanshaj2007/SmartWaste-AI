# SmartWaste AI — Waste Collection Time Prediction & Route Optimization Platform

SmartWaste AI is an end-to-end, full-stack municipal waste management platform that monitors waste bin fill levels, predicts remaining time until capacity (`time_until_full_hours`) using a Scikit-learn `RandomForestRegressor`, and generates collection routes using a Greedy Nearest-Neighbor heuristic with Haversine distance (plus optional OSRM road-network routing).

> **Simulated Data Notice:** The initial prototype uses a synthetic dataset for ML training/evaluation and simulated bin readings for demonstration. Real-world municipal sensor records are required before making operational accuracy claims.

---

## 1. Problem Statement

Municipal waste collection teams often operate on fixed schedules, leading to two costly failure modes:
1. **Overflowing bins** in high-traffic zones when waste accumulates faster than expected.
2. **Unnecessary pickups** of partially empty bins, wasting fuel, vehicle capacity, and crew hours.

SmartWaste AI addresses this by combining **fill-time forecasting** with **urgency-aware route planning**.

---

## 2. Features

- **Overview Dashboard**: Live KPIs (total bins, urgent bins, average fill level, predictions count), fill-level distribution chart, and latest route summary.
- **Waste Bin Management**: Full CRUD (create, search, filter by zone/urgency, quick fill-level updates, delete) with historical reading logs.
- **Prediction Centre**: On-demand `time_until_full_hours` inference with feature-snapshot transparency, 100%-capacity policy handling, and held-out model evaluation metrics.
- **Route Optimization & Interactive Map**: Depot selection, urgency thresholds, max stops, vehicle capacity constraints, Leaflet map visualization, and automatic comparison against an input-order baseline.
- **Analytics**: Historical fill readings chart, time-period filtering, model vs. baseline comparison table, and collection run history.
- **Settings & System Info**: Live API, PostgreSQL, and ML model health check.

---

## 3. Architecture

```mermaid
flowchart LR
    UI["React + Vite Frontend<br/>(Leaflet, Recharts, Axios)"] -->|REST / JSON| API["FastAPI Backend<br/>(Pydantic, SQLAlchemy)"]
    API --> DB[("PostgreSQL<br/>WasteBins, Readings, Predictions, Runs, Stops")]
    API --> ML["Scikit-learn Pipeline<br/>(RandomForestRegressor + Joblib)"]
    API --> OPT["Route Optimizer<br/>(Greedy Nearest-Neighbor + Haversine)"]
    OPT -.->|Optional| OSRM["OSRM Road Routing API"]
```

---

## 4. Technology Stack & Design Decisions

| Layer | Technology | Rationale |
|---|---|---|
| Frontend | React 18, Vite, React Router, Axios, Recharts, React-Leaflet, Lucide | Fast component development, responsive data visualization, and interactive OpenStreetMap rendering without paid map keys. |
| Backend | Python 3.12, FastAPI, Pydantic v2, Uvicorn | Strict request/response validation, automatic OpenAPI docs (`/docs`), and clean dependency injection. |
| Database | PostgreSQL 16, SQLAlchemy 2.0, Alembic | Normalized relational schema with foreign keys, check constraints, indexes, and version-controlled migrations. Core Haversine math runs at the application layer so PostGIS is optional. |
| ML Pipeline | Pandas, NumPy, Scikit-learn (`RandomForestRegressor`), Joblib | Reproducible tabular regression with group-aware splitting and fast serialized inference. |
| Routing | Custom Greedy Nearest-Neighbor + Haversine + Optional OSRM | Zero-dependency baseline routing that always works offline, with graceful fallback if OSRM is disabled or unreachable. |
| Testing & CI | Pytest, Vitest, React Testing Library, Docker Compose, GitHub Actions | Isolated unit/integration tests for both backend and frontend. |

---

## 5. Database Schema

```mermaid
erDiagram
    waste_bins ||--o{ bin_readings : has
    waste_bins ||--o{ predictions : receives
    waste_bins ||--o{ collection_stops : visited_in
    collection_runs ||--o{ collection_stops : contains

    waste_bins {
        int id PK
        string bin_code UK
        string name
        string zone
        float latitude
        float longitude
        float capacity_liters
        float current_fill_level
        string status
        bool is_simulated
    }
    bin_readings {
        int id PK
        int bin_id FK
        float observed_fill_level
        datetime reading_timestamp
        string source
    }
    predictions {
        int id PK
        int bin_id FK
        float predicted_time_until_full_hours
        datetime prediction_timestamp
        string model_version
        json input_snapshot
    }
    collection_runs {
        int id PK
        string depot_name
        float depot_latitude
        float depot_longitude
        string routing_mode
        float estimated_distance_km
        float estimated_duration_minutes
        float baseline_distance_km
    }
    collection_stops {
        int id PK
        int collection_run_id FK
        int bin_id FK
        int stop_sequence
        float distance_from_prev_km
        float cumulative_distance_km
        float estimated_arrival_minutes
    }
```

---

## 6. ML Methodology & Actual Evaluation Results

- **Target**: `time_until_full_hours` (estimated hours remaining before reaching 100% capacity — distinct from collection operation duration).
- **Features**: `current_fill_level`, `recent_generation_rate_pct_per_hour`, `capacity_liters`, `hour_of_day`, `day_of_week`, `is_weekend`, `prev_fill_level_4h`.
- **Leakage Prevention**: Data is split using `GroupShuffleSplit(test_size=0.2, random_state=42)` grouped by `bin_group_id` so repeated observations of the same bin never appear in both train and test sets.
- **Capacity Policy**: Bins with `current_fill_level >= 100%` deterministically return `0.0` hours with an explicit `policy_note`. Model outputs are clamped to `[0.0, 720.0]` hours.

### Actual Execution Results (4,000 synthetic rows: 3,200 train / 800 held-out test)

| Model | MAE (hours) | RMSE (hours) | R² Score |
|---|---|---|---|
| **RandomForestRegressor (`rf-v1.0.0-synthetic`)** | **2.2809** | **3.7390** | **0.9754** |
| `DummyRegressor(strategy="median")` Baseline | 17.3436 | 25.0075 | -0.0997 |

*Limitation*: These metrics reflect performance on held-out **synthetic** data generated from documented diurnal/weekend assumptions. Real-world deployment requires historical IoT sensor data for valid evaluation.

---

## 7. Route Optimization Algorithm

1. Filter active bins (optionally `only_urgent` where `current_fill_level >= 75%` or `predicted_time_until_full_hours <= 12h`).
2. Starting at the selected depot, iteratively pick the nearest unvisited eligible bin using **Haversine distance** (prioritizing urgent bins first when enabled) while respecting `max_stops` and `vehicle_capacity_liters`.
3. Estimate travel time using a configurable assumed urban speed (default `25.0 km/h`) plus `4.0 min` service time per stop, or use **OSRM** road-network geometry/duration when `OSRM_ENABLED=true`.
4. Compare the resulting route distance and duration against an **input-order baseline** over the exact same stops.

*Limitation*: Greedy Nearest-Neighbor is a fast $O(N^2)$ heuristic and does not guarantee the globally optimal Traveling Salesman route.

---

## 8. Setup Instructions

### Option A: Docker Compose (Recommended)
```bash
cp .env.example .env
docker compose up --build
```
- Frontend: `http://localhost:5173`
- Backend API & OpenAPI Docs: `http://localhost:8000/docs`

### Option B: Local Development (Without Docker for App)
1. **Start PostgreSQL** (e.g., local Postgres or `docker run -d --name smartwaste-postgres -e POSTGRES_USER=smartwaste -e POSTGRES_PASSWORD=smartwaste_dev -e POSTGRES_DB=smartwaste_db -p 5432:5432 postgres:16-alpine`).
2. **Backend**:
   ```bash
   cd backend
   cp .env.example .env
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   alembic upgrade head
   python -m app.db.seed
   python -m app.ml.train
   uvicorn app.main:app --reload --port 8000
   ```
3. **Frontend**:
   ```bash
   cd frontend
   cp .env.example .env
   npm install
   npm run dev
   ```

---

## 9. API Endpoints

- `GET /api/health` — API, PostgreSQL, and ML model status
- `GET /api/bins` — Paginated bin list with search (`q`), `zone`, `min_fill`, `urgent_only`
- `GET /api/bins/{bin_id}` — Bin detail with recent `BinReading`s
- `POST /api/bins` — Register a new bin
- `PATCH /api/bins/{bin_id}` — Update bin fields (logs new reading if fill changed)
- `DELETE /api/bins/{bin_id}` — Delete bin
- `GET /api/predictions` — Paginated prediction history
- `POST /api/predictions/predict` — Generate and persist `time_until_full_hours` prediction
- `POST /api/routes/optimize` — Generate and persist optimized route + baseline comparison
- `GET /api/routes` — Paginated collection run history
- `GET /api/routes/{route_id}` — Full route details and ordered stops
- `GET /api/analytics/summary` — Aggregated KPIs, fill distribution, readings, and model metadata

---

## 10. Automated Tests & Actual Status

### Backend (`pytest`)
```bash
cd backend
.venv/bin/pytest -v
```
**Actual Result**: `7 passed in 1.43s` (health, bin CRUD & duplicate conflict, coordinate/fill validation, prediction endpoint & 404/422 handling, model loading & 100%-capacity policy, Haversine & route ordering, empty-bin route handling).

### Frontend (`vitest` & `vite build`)
```bash
cd frontend
npm test
npm run build
```
**Actual Result**: `4 passed` (overview loading/error states, bin list rendering, prediction form validation, route summary rendering) and production `vite build` succeeded.

---

## 11. Screenshots Guide

Once running locally (`http://localhost:5173`), capture screenshots for your portfolio:
1. `docs/screenshots/overview.png` — Overview Dashboard with KPIs and fill distribution chart.
2. `docs/screenshots/bins.png` — Waste Bin Management table and creation form.
3. `docs/screenshots/predictions.png` — Prediction Centre showing estimated hours and feature snapshot.
4. `docs/screenshots/route-map.png` — Route Optimizer with Leaflet map, depot, and ordered stops.

---

## 12. CV & Interview Readiness

### Concise Resume Project Description
> **SmartWaste AI** — Full-stack municipal waste collection platform built with React, FastAPI, PostgreSQL, and Scikit-learn. Predicts bin fill-up times (`RandomForestRegressor`) and plans urgency-prioritized collection routes (Greedy Nearest-Neighbor + Haversine / optional OSRM) with interactive Leaflet maps and automated CI tests.

### Resume Bullet Templates (Fill in only with real/measured figures)
- *Built an end-to-end waste collection platform using React, FastAPI, and PostgreSQL (`[N]` REST endpoints, Alembic migrations, and `[N]` automated Pytest/Vitest tests).*
- *Trained a `RandomForestRegressor` with group-aware train/test splitting to predict bin time-until-full, achieving `[MAE]` hours MAE vs. `[Baseline MAE]` hours on held-out `[synthetic/real]` test data.*
- *Implemented a Greedy Nearest-Neighbor route optimizer with Haversine distance and optional OSRM fallback, reducing planned route distance by `[X]%` compared to an input-order baseline across `[N]` test stops.*

### Technical Interview Questions
1. **ML Leakage**: Why did you use `GroupShuffleSplit` by `bin_group_id` instead of a standard random split?
2. **Algorithm Trade-offs**: What is the time complexity of Greedy Nearest-Neighbor ($O(N^2)$), and when would you replace it with 2-opt or OR-Tools VRP?
3. **Database Design**: Why separate `waste_bins` (current state) from `bin_readings` (time-series observations) and `predictions`?
4. **Resilience**: How does the system behave if OSRM is disabled or times out?

### Troubleshooting
- **Database connection refused**: Ensure PostgreSQL is running on port `5432` and `DATABASE_URL` in `backend/.env` matches your credentials.
- **Model not found**: Run `python -m app.ml.train` inside `backend/` before starting Uvicorn.
- **CORS error in browser**: Verify `CORS_ORIGINS` in `backend/.env` includes `http://localhost:5173`.
