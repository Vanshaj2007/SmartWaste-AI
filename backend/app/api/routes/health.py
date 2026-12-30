from datetime import datetime, timezone
import logging

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.session import get_db
from app.schemas.waste import HealthResponse
from app.services.prediction_service import get_predictor

logger = logging.getLogger(__name__)
router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
def health_check(db: Session = Depends(get_db)) -> HealthResponse:
    """Check API, PostgreSQL database, and ML model availability."""
    settings = get_settings()
    db_status = "connected"
    try:
        db.execute(text("SELECT 1"))
    except Exception as exc:
        logger.error("Database health check failed: %s", exc)
        db_status = "unavailable"

    predictor = get_predictor()
    model_loaded = predictor.is_loaded()
    model_version = predictor.get_metadata().get("model_version") if model_loaded else None

    return HealthResponse(
        status="ok" if db_status == "connected" else "degraded",
        database=db_status,
        model_loaded=model_loaded,
        model_version=model_version,
        using_simulated_data=settings.USING_SIMULATED_DATA,
        timestamp=datetime.now(timezone.utc),
    )
