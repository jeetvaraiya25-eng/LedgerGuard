"""FastAPI dependencies for the verified Supabase user."""

import logging
from typing import Annotated
from uuid import UUID

from fastapi import Header, Request

from app.exceptions import AppError
from app.limits import check_request
from app.security.tokens import (
    TokenRejected,
    header_facts,
    issuer_for,
    jwks_key_resolver,
    verify_access_token,
)

logger = logging.getLogger(__name__)


def get_current_user_id(
    request: Request,
    authorization: Annotated[str | None, Header()] = None,
) -> UUID:
    """Read the bearer token and return its verified subject."""
    settings = request.app.state.settings
    if not settings.supabase_url:
        raise AppError(
            code="auth_not_configured",
            message="Authentication is not configured.",
            status_code=503,
        )
    try:
        token = _bearer_token(authorization)
    except AppError:
        check_request(settings, "invalid", request.method, request.url.path)
        raise
    try:
        issuer = issuer_for(settings.supabase_url)
        user = verify_access_token(token, issuer=issuer, key_resolver=jwks_key_resolver(issuer))
        check_request(settings, user, request.method, request.url.path)
        return user
    except TokenRejected as rejected:
        check_request(settings, "invalid", request.method, request.url.path)
        algorithm, kid_present = header_facts(token)
        logger.warning(
            "Access token rejected reason=%s alg=%s kid_present=%s",
            rejected.reason,
            algorithm,
            kid_present,
        )
        if rejected.reason == "jwks_unavailable":
            raise AppError(
                code="auth_unavailable",
                message="Sign-in could not be verified.",
                status_code=503,
            ) from None
        raise AppError(
            code="unauthenticated",
            message="Sign in is required.",
            status_code=401,
        ) from None


def _bearer_token(authorization: str | None) -> str:
    if not authorization:
        raise AppError(code="unauthenticated", message="Sign in is required.", status_code=401)
    scheme, _, value = authorization.partition(" ")
    if scheme.lower() != "bearer" or not value.strip():
        raise AppError(code="unauthenticated", message="Sign in is required.", status_code=401)
    return value.strip()
