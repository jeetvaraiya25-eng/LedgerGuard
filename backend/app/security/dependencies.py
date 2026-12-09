"""FastAPI dependencies for the verified Supabase user."""

from typing import Annotated
from uuid import UUID

from fastapi import Header, Request

from app.exceptions import AppError
from app.security.tokens import TokenRejected, issuer_for, jwks_key_resolver, verify_access_token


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
    token = _bearer_token(authorization)
    try:
        issuer = issuer_for(settings.supabase_url)
        return verify_access_token(token, issuer=issuer, key_resolver=jwks_key_resolver(issuer))
    except TokenRejected:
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
