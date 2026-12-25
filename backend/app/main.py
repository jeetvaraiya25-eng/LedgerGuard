"""LedgerGuard FastAPI application."""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import Settings, get_settings
from app.exceptions import register_exception_handlers
from app.logging_config import configure_logging
from app.routes.account import router as account_router
from app.routes.finance import router as finance_router
from app.routes.health import router as health_router

logger = logging.getLogger(__name__)

DESCRIPTION = (
    "LedgerGuard API is the backend for a financial reconciliation platform. "
    "This release serves liveness, database readiness, signed-in profile and "
    "workspace routes, and workspace-scoped financial datasets, reconciliation "
    "runs, human review, audit events, and execution streams. Access tokens "
    "are verified Supabase tokens. The API queues reconciliation work. A "
    "standalone worker, or the optional combined worker, executes it. "
    "Authorization is an internal reconciliation decision and does not move money."
)


@asynccontextmanager
async def _lifespan(application: FastAPI):
    from app.workers.combined import start_combined_worker, stop_combined_worker

    start_combined_worker(application.state.settings)
    try:
        yield
    finally:
        stop_combined_worker()


def create_app(settings: Settings | None = None) -> FastAPI:
    """Build the API. A missing database or provider key does not prevent startup."""
    resolved = settings if settings is not None else get_settings()
    configure_logging(resolved.log_level)
    application = FastAPI(
        title=resolved.app_name,
        version=resolved.app_version,
        description=DESCRIPTION,
        docs_url="/docs",
        openapi_url="/openapi.json",
        lifespan=_lifespan,
    )
    application.state.settings = resolved
    register_exception_handlers(application)
    from app.limits import RequestLimits
    application.add_middleware(RequestLimits)
    application.add_middleware(
        CORSMiddleware,
        allow_origins=resolved.cors_origin_list,
        allow_credentials=True,
        expose_headers=["Retry-After"],
        allow_methods=["DELETE", "GET", "OPTIONS", "PATCH", "POST", "PUT"],
        allow_headers=["Accept", "Authorization", "Content-Type", "Last-Event-ID"],
    )
    application.include_router(health_router)
    application.include_router(account_router)
    application.include_router(finance_router)
    logger.info(
        "LedgerGuard API configured env=%s version=%s cors_origin_count=%s "
        "database_configured=%s supabase_configured=%s gemini_configured=%s",
        resolved.app_env,
        resolved.app_version,
        len(resolved.cors_origin_list),
        resolved.is_configured(resolved.database_url),
        bool(resolved.supabase_url),
        resolved.is_configured(resolved.gemini_api_key),
    )
    return application


app = create_app()
