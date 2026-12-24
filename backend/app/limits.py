"""Atomic fixed-window quotas. Callers own the transaction."""
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.exceptions import AppError


def denied(message, seconds):
    return AppError(code="rate_limited", status_code=429, message=message,
                    detail={"retry_after": max(1, int(seconds))})


def charge(session, scope, limit, message, amount=1, seconds=86400):
    # Database time keeps replicas aligned. Reuse one row per principal and metric.
    now = int(session.scalar(text("SELECT floor(extract(epoch FROM statement_timestamp()))")))
    period = now // seconds
    used = session.scalar(text("""
        INSERT INTO usage_limits AS u (scope, period, used)
        SELECT :scope, :period, :amount WHERE :amount <= :cap
        ON CONFLICT (scope) DO UPDATE SET
          used = CASE WHEN u.period < excluded.period THEN excluded.used ELSE u.used + excluded.used END,
          period = greatest(u.period, excluded.period)
        WHERE u.period < excluded.period OR u.used + excluded.used <= :cap
        RETURNING used
    """), dict(scope=scope, period=period, amount=amount, cap=limit))
    if used is None:
        raise denied(message, seconds - now % seconds)


def check_request(settings, user, method, path):
    from app.database.connection import create_db_engine
    if settings.app_env.strip().lower() != "production":
        return
    try:
        with Session(create_db_engine(settings)) as session, session.begin():
            def count(metric, cap, seconds=60):
                charge(session, f"{metric}:{user}", cap, "Request limit reached. Please try again later.", seconds=seconds)
            if user == "invalid":
                count("auth", settings.invalid_auth_per_minute)
                return
            if user is None:
                count("ingress", settings.ingress_per_minute)
                return
            count("api", settings.api_per_minute)
            if method in {"POST", "PATCH", "PUT", "DELETE"}:
                count("writes", settings.writes_per_minute)
                if path.endswith(("/runs", "/files", "/experiments", "/sample", "/samples")):
                    count("expensive", settings.expensive_per_minute)
                if path.rstrip("/") == "/workspaces":
                    count("workspaces", settings.workspaces_per_day, 86400)
    except AppError:
        raise
    except Exception:
        raise AppError(code="unavailable", message="Service temporarily unavailable.", status_code=503) from None


class RequestLimits:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["path"] == "/health":
            return await self.app(scope, receive, send)
        from starlette.concurrency import run_in_threadpool
        from starlette.responses import JSONResponse
        from app.exceptions import error_payload
        try:
            await run_in_threadpool(check_request, scope["app"].state.settings, None, scope["method"], scope["path"])
            if scope["method"] in {"POST", "PUT", "PATCH", "DELETE"}:
                cap = 1100000 if scope["path"].endswith("/files") else 65536
                body = bytearray()
                while True:
                    event = await receive()
                    if event["type"] == "http.disconnect":
                        return
                    chunk = event.get("body", b"")
                    if len(body) + len(chunk) > cap:
                        raise AppError(code="validation_error", status_code=413, message="Request too large. Upload files up to 1 MB.")
                    body.extend(chunk)
                    if not event.get("more_body"):
                        break

                async def replay():
                    nonlocal body
                    if body is None:
                        return await receive()
                    data, body = bytes(body), None
                    return {"type": "http.request", "body": data}
                return await self.app(scope, replay, send)
        except AppError as error:
            response = JSONResponse(error_payload(code=error.code, message=error.message, detail=error.detail),
                                    status_code=error.status_code,
                                    headers={"Retry-After": str(error.detail["retry_after"])} if error.status_code == 429 else {})
            return await response(scope, receive, send)
        return await self.app(scope, receive, send)
