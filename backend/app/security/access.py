"""Ownership checks for profiles and workspaces.

The database login can bypass Row Level Security. These operations always
scope rows to the verified token subject.
"""

from collections.abc import Generator
from datetime import datetime, timezone
from uuid import UUID, uuid4

from fastapi import Request
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database.connection import DatabaseUnavailable, get_db_session
from app.currency import DEFAULT_CURRENCY, normalize_currency
from app.database.models import UserProfile, Workspace
from app.exceptions import AppError
from app.schemas.users import UserProfileWrite
from app.schemas.workspaces import WorkspaceCreate


class AccountStore:
    """Persistence used by account routes. Tests can replace this."""

    def get_profile(self, user_id: UUID) -> UserProfile | None:
        raise NotImplementedError

    def save_profile(self, profile: UserProfile) -> UserProfile:
        raise NotImplementedError

    def list_workspaces(self, user_id: UUID) -> list[Workspace]:
        raise NotImplementedError

    def get_workspace(self, user_id: UUID, workspace_id: UUID) -> Workspace | None:
        raise NotImplementedError

    def add_workspace(self, workspace: Workspace) -> Workspace:
        raise NotImplementedError


class SessionAccountStore(AccountStore):
    def __init__(self, session: Session) -> None:
        self._session = session

    def get_profile(self, user_id: UUID) -> UserProfile | None:
        return self._session.get(UserProfile, user_id)

    def save_profile(self, profile: UserProfile) -> UserProfile:
        self._session.add(profile)
        self._session.flush()
        return profile

    def list_workspaces(self, user_id: UUID) -> list[Workspace]:
        rows = self._session.scalars(
            select(Workspace).where(Workspace.owner_id == user_id).order_by(Workspace.created_at)
        )
        return list(rows)

    def get_workspace(self, user_id: UUID, workspace_id: UUID) -> Workspace | None:
        workspace = self._session.get(Workspace, workspace_id)
        if workspace is None or workspace.owner_id != user_id:
            return None
        return workspace

    def add_workspace(self, workspace: Workspace) -> Workspace:
        self._session.add(workspace)
        self._session.flush()
        return workspace


def get_account_store(request: Request) -> Generator[AccountStore, None, None]:
    """Open a database session. A missing database becomes a safe API error."""
    generator = get_db_session(request.app.state.settings)
    try:
        session = next(generator)
    except DatabaseUnavailable:
        raise AppError(
            code="database_unavailable",
            message="The database is unavailable.",
            status_code=503,
        ) from None
    try:
        yield SessionAccountStore(session)
    except Exception as exc:
        try:
            generator.throw(exc)
        except StopIteration:
            return
        raise
    else:
        try:
            next(generator)
        except StopIteration:
            return


def save_own_profile(store: AccountStore, user_id: UUID, body: UserProfileWrite) -> UserProfile:
    """Create or update the signed-in user's profile. The id is the token subject."""
    if body.avatar_url and not body.avatar_url.startswith("https://"):
        raise AppError(
            code="validation_error",
            message="Avatar URL must use https.",
            status_code=422,
        )
    now = datetime.now(timezone.utc)
    profile = store.get_profile(user_id)
    if profile is None:
        profile = UserProfile(
            id=user_id,
            display_name=body.display_name,
            avatar_url=body.avatar_url,
            default_currency=body.default_currency or DEFAULT_CURRENCY,
            created_at=now,
            updated_at=now,
        )
    else:
        if body.display_name is not None:
            profile.display_name = body.display_name
        if body.avatar_url is not None:
            profile.avatar_url = body.avatar_url
        if body.default_currency is not None:
            profile.default_currency = body.default_currency
        profile.updated_at = now
    try:
        return store.save_profile(profile)
    except IntegrityError:
        raise AppError(
            code="profile_not_saved",
            message="The profile could not be saved.",
            status_code=409,
        ) from None


def create_own_workspace(store: AccountStore, user_id: UUID, body: WorkspaceCreate) -> Workspace:
    """Create a workspace owned by the token subject."""
    now = datetime.now(timezone.utc)
    profile = store.get_profile(user_id)
    currency = body.currency or (profile.default_currency if profile is not None else DEFAULT_CURRENCY)
    if normalize_currency(currency) is None:
        raise AppError(code="validation_error", message="Choose a supported currency.", status_code=422)
    workspace = Workspace(
        id=uuid4(),
        owner_id=user_id,
        name=body.name,
        description=body.description,
        currency=currency,
        created_at=now,
        updated_at=now,
    )
    try:
        return store.add_workspace(workspace)
    except IntegrityError:
        raise AppError(
            code="workspace_exists",
            message="A workspace with that name already exists.",
            status_code=409,
        ) from None
