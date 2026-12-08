"""Liveness and database readiness. Neither route checks authentication or Gemini."""

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from app.config import DEFAULT_SERVICE_NAME
from app.database.connection import DatabaseUnavailable, check_database
from app.schemas.common import HealthResponse, ReadinessResponse

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
def read_health(request: Request) -> HealthResponse:
    settings = request.app.state.settings
    return HealthResponse(
        status="ok",
        service=DEFAULT_SERVICE_NAME,
        version=settings.app_version,
    )


@router.get("/health/ready", response_model=ReadinessResponse)
def read_readiness(request: Request) -> ReadinessResponse | JSONResponse:
    try:
        check_database(request.app.state.settings)
    except DatabaseUnavailable:
        return JSONResponse(
            status_code=503,
            content={"status": "unavailable", "database": "disconnected"},
        )
    return ReadinessResponse(status="ready", database="connected")
