"""Map database failures to fixed client messages. Driver text is not returned."""

from sqlalchemy.exc import SQLAlchemyError

from app.exceptions import AppError

_TOKENS = {
    "append_only": ("conflict", "Audit records cannot be changed.", 409),
    "source_immutable": ("conflict", "Source records cannot be changed.", 409),
    "allocation_immutable": ("conflict", "Allocations cannot be changed.", 409),
    "over_allocation": ("integrity_rejected", "This allocation exceeds the source amount.", 422),
    "unknown_record": ("integrity_rejected", "The allocation names a record that is not in the dataset.", 422),
    "stale_checkpoint": ("conflict", "A newer checkpoint already exists.", 409),
    "attempt_immutable": ("conflict", "A model attempt cannot be reused.", 409),
    "workspace_owner": ("validation_error", "The workspace owner does not match.", 422),
}


def raise_mapped(exc: SQLAlchemyError) -> None:
    orig = getattr(exc, "orig", None)
    sqlstate = getattr(orig, "sqlstate", None)
    diag = getattr(orig, "diag", None)
    message = getattr(diag, "message_primary", "") if diag is not None else ""
    if isinstance(message, str) and message in _TOKENS:
        code, text, status = _TOKENS[message]
        raise AppError(code=code, message=text, status_code=status) from None
    if sqlstate == "23505":
        raise AppError(code="conflict", message="This action conflicts with an existing record.", status_code=409) from None
    if sqlstate == "23503":
        raise AppError(code="conflict", message="The related record is not in this workspace.", status_code=409) from None
    if sqlstate == "23514":
        raise AppError(code="validation_error", message="The database rejected this record.", status_code=422) from None
    raise AppError(code="database_unavailable", message="Database is unavailable.", status_code=503) from None


def flush(session) -> None:
    try:
        session.flush()
    except SQLAlchemyError as exc:
        session.rollback()
        raise_mapped(exc)
