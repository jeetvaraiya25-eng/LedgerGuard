"""Verify Supabase access tokens. The token value is never logged."""

from collections.abc import Callable
from uuid import UUID
from urllib.parse import urlparse

import jwt
from jwt import PyJWKClient, PyJWKClientConnectionError, PyJWKClientError

_KNOWN_ALGS = {"HS256", "RS256", "RS384", "RS512", "ES256", "ES384", "ES512", "EdDSA"}
_ASYMMETRIC_ALGS = ["ES256", "RS256"]


class TokenRejected(Exception):
    """The access token cannot be used. The message stays empty on purpose."""

    def __init__(self, reason: str = "rejected") -> None:
        self.reason = reason
        super().__init__()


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
        try:
            return client.get_signing_key_from_jwt(token).key
        except PyJWKClientConnectionError:
            raise TokenRejected("jwks_unavailable") from None
        except PyJWKClientError:
            raise TokenRejected("unknown_key") from None

    return resolve


def header_facts(token: str) -> tuple[str, bool]:
    """Return a non-secret algorithm label and whether a key id is present."""
    try:
        header = jwt.get_unverified_header(token)
    except Exception:
        return "unreadable", False
    algorithm = header.get("alg")
    label = algorithm if isinstance(algorithm, str) and algorithm in _KNOWN_ALGS else "other"
    return label, bool(header.get("kid"))


def verify_access_token(
    token: str,
    *,
    issuer: str,
    key_resolver: Callable[[str], object],
    audience: str = "authenticated",
) -> UUID:
    """Return the token subject after signature, issuer, audience, and expiry checks."""
    if not token or token.count(".") != 2:
        raise TokenRejected("malformed")
    algorithm, _kid_present = header_facts(token)
    if algorithm not in {"ES256", "RS256"}:
        raise TokenRejected("algorithm")
    try:
        key = key_resolver(token)
    except TokenRejected:
        raise
    except Exception:
        raise TokenRejected("unknown_key") from None
    try:
        payload = jwt.decode(
            token,
            key,
            algorithms=_ASYMMETRIC_ALGS,
            audience=audience,
            issuer=issuer,
            options={"require": ["exp", "sub", "iss", "aud"]},
        )
    except jwt.ExpiredSignatureError:
        raise TokenRejected("expired") from None
    except jwt.InvalidIssuerError:
        raise TokenRejected("issuer") from None
    except jwt.InvalidAudienceError:
        raise TokenRejected("audience") from None
    except jwt.InvalidSignatureError:
        raise TokenRejected("signature") from None
    except Exception:
        raise TokenRejected("rejected") from None
    try:
        return UUID(str(payload["sub"]))
    except Exception:
        raise TokenRejected("subject") from None
