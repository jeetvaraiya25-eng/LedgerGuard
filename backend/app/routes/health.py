"""Process health. This route does not check external providers."""

from fastapi import APIRouter, Request

from app.config import DEFAULT_SERVICE_NAME
from app.schemas.common import HealthResponse

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
def read_health(request: Request) -> HealthResponse:
    settings = request.app.state.settings
    return HealthResponse(
        status="ok",
        service=DEFAULT_SERVICE_NAME,
        version=settings.app_version,
    )
