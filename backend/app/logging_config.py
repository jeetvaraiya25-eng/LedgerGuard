"""Structured application logging with redaction of credential-bearing text."""

import json
import logging
import re
from datetime import datetime, timezone

_BEARER = re.compile(r"(?i)\bBearer\s+[A-Za-z0-9\-._~+/]+=*")
_ASSIGNMENT = re.compile(
    r"(?i)\b("
    r"password|passwd|access_token|refresh_token|recovery_token|id_token|"
    r"api_key|secret|authorization|supabase_key|supabase_publishable_key|"
    r"gemini_api_key|database_url"
    r")(\s*[:=]\s*)(\S+)"
)
_URL_USERINFO = re.compile(r"\b([a-z][a-z0-9+.-]*://[^/\s:@]+:)([^@\s/]+)@")
_QUERY_SECRET = re.compile(
    r"(?i)([?&](?:password|passwd|api_key|apikey|access_token|refresh_token|token)=)[^&\s]+"
)
_SUPABASE_TOKEN = re.compile(r"\b(?:sb_publishable|sb_secret|sbp)_[A-Za-z0-9_\-]+")

_configured = False


def redact(text: str) -> str:
    """Remove passwords, bearer tokens, and URL userinfo from a log or error string."""
    redacted = _BEARER.sub("Bearer [REDACTED]", text)
    redacted = _ASSIGNMENT.sub(lambda match: f"{match.group(1)}{match.group(2)}[REDACTED]", redacted)
    redacted = _URL_USERINFO.sub(r"\1[REDACTED]@", redacted)
    redacted = _QUERY_SECRET.sub(r"\1[REDACTED]", redacted)
    redacted = _SUPABASE_TOKEN.sub("[REDACTED]", redacted)
    return redacted


def redact_record(record: logging.LogRecord) -> None:
    """Redact a log record before any handler, including the test capture, formats it."""
    if getattr(record, "_ledgerguard_redacted", False):
        return
    message = redact(record.getMessage())
    if record.exc_info:
        message = f"{message}\n{redact(logging.Formatter().formatException(record.exc_info))}"
        record.exc_info = None
        record.exc_text = None
    record.msg = message
    record.args = ()
    record._ledgerguard_redacted = True


def _install_record_redaction() -> None:
    if getattr(logging.Logger.handle, "_ledgerguard", False):
        return
    original_handle = logging.Logger.handle

    def handle(self: logging.Logger, record: logging.LogRecord) -> None:
        redact_record(record)
        original_handle(self, record)

    handle._ledgerguard = True  # type: ignore[attr-defined]
    logging.Logger.handle = handle  # type: ignore[method-assign]


class RedactionFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        redact_record(record)
        return True


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, str] = {
            "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "level": record.levelname,
            "logger": record.name,
            "message": redact(record.getMessage()),
        }
        if record.exc_info:
            payload["exception"] = redact(self.formatException(record.exc_info))
        return json.dumps(payload, ensure_ascii=True)


def configure_logging(level: str) -> None:
    """Attach one JSON handler to the root logger and honor the requested level."""
    global _configured
    _install_record_redaction()
    root = logging.getLogger()
    root.setLevel(level.upper())
    if not any(isinstance(item, RedactionFilter) for item in root.filters):
        root.addFilter(RedactionFilter())
    if not _configured:
        handler = logging.StreamHandler()
        handler.setFormatter(JsonFormatter())
        root.addHandler(handler)
        _configured = True
    for name in ("uvicorn", "uvicorn.error", "uvicorn.access"):
        server_logger = logging.getLogger(name)
        server_logger.handlers.clear()
        server_logger.propagate = True
    for name in (
        "sqlalchemy",
        "sqlalchemy.engine",
        "sqlalchemy.pool",
        "sqlalchemy.orm",
        "sqlalchemy.dialects",
        "psycopg",
    ):
        logging.getLogger(name).setLevel(logging.WARNING)
