"""Verify Supabase access tokens. The token value is never logged."""

from collections.abc import Callable
from uuid import UUID
from urllib.parse import urlparse

import jwt
from jwt import PyJWKClient

class TokenRejected(Exception):
    """The access token cannot be used. The message stays empty on purpose."""


_jwks_clients: dict[str, PyJWKClient] = {}


def issuer_for(supabase_url: str) -> str:
    """Return the expected issuer for a Supabase project URL."""
    base = supabase_url.strip().rstrip("/")
    parsed = urlparse(base)
    host = parsed.hostname or ""
    if parsed.scheme != "https" or not host.endswith(".supabase.co"):
        raise TokenRejected
    return f"{base}/auth/v1"


def jwks_key_resolver(issuer: str) -> Callable[[str], object]:
    """Resolve a signing key from the project JWKS. Keys are cached by PyJWT."""
    url = f"{issuer.rstrip('/')}/.well-known/jwks.json"
    client = _jwks_clients.get(url)
    if client is None:
        client = PyJWKClient(url, cache_keys=True, lifespan=3600)
        _jwks_clients[url] = client

    def resolve(token: str) -> object:
        return client.get_signing_key_from_jwt(token).key

    return resolve


def verify_access_token(
    token: str,
    *,
    issuer: str,
    key_resolver: Callable[[str], object],
    audience: str = "authenticated",
) -> UUID:
    """Return the token subject after signature, issuer, audience, and expiry checks."""
    if not token or token.count(".") != 2:
        raise TokenRejected
    try:
        payload = jwt.decode(
            token,
            key_resolver(token),
            algorithms=["ES256", "RS256"],
            audience=audience,
            issuer=issuer,
            options={"require": ["exp", "sub", "iss", "aud"]},
        )
        return UUID(str(payload["sub"]))
    except Exception:
        raise TokenRejected from None
