"""Foundational ownership tables.

Supabase Auth remains the source of identity. These tables do not store
passwords or session tokens.

Deletion behavior:

- Deleting an ``auth.users`` row deletes the matching profile. The foreign key
  is created in the migration and does not change the managed auth table.
- Deleting a profile deletes the workspaces it owns.
- Workspaces are private to one owner. Team membership is not modeled.
"""

import uuid
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Index,
    String,
    Table,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.currency import DEFAULT_CURRENCY, currency_check_sql
from app.database.base import Base
import app.database.finance  # noqa: F401

# Supabase owns this table. It is registered so the ORM can resolve the profile
# foreign key during flush. Alembic ignores the auth schema and does not create it.
auth_users = Table(
    "users",
    Base.metadata,
    Column("id", Uuid(as_uuid=True), primary_key=True),
    schema="auth",
)


def _timestamp() -> Mapped[datetime]:
    return mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class UserProfile(Base):
    """Application profile for one Supabase Auth user."""

    __tablename__ = "user_profiles"
    __table_args__ = (
        CheckConstraint(
            "display_name IS NULL OR char_length(btrim(display_name)) > 0",
            name="user_profiles_display_name_not_blank",
        ),
        CheckConstraint(
            "avatar_url IS NULL OR char_length(btrim(avatar_url)) > 0",
            name="user_profiles_avatar_url_not_blank",
        ),
        CheckConstraint(currency_check_sql("default_currency"), name="user_profiles_default_currency"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("auth.users.id", ondelete="CASCADE"),
        primary_key=True,
    )
    display_name: Mapped[str | None] = mapped_column(String(120))
    avatar_url: Mapped[str | None] = mapped_column(String(2048))
    default_currency: Mapped[str] = mapped_column(String(3), nullable=False, default=DEFAULT_CURRENCY, server_default=DEFAULT_CURRENCY)
    created_at: Mapped[datetime] = _timestamp()
    updated_at: Mapped[datetime] = _timestamp()


class Workspace(Base):
    """Private workspace owned by one profile."""

    __tablename__ = "workspaces"
    __table_args__ = (
        CheckConstraint(
            "char_length(btrim(name)) > 0",
            name="workspaces_name_not_blank",
        ),
        CheckConstraint(
            "description IS NULL OR char_length(btrim(description)) > 0",
            name="workspaces_description_not_blank",
        ),
        UniqueConstraint("owner_id", "name", name="workspaces_owner_name_unique"),
        CheckConstraint(currency_check_sql("currency"), name="workspaces_currency"),
        Index("workspaces_owner_id_idx", "owner_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        server_default=func.gen_random_uuid(),
    )
    owner_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("user_profiles.id", ondelete="CASCADE"),
        nullable=False,
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str | None] = mapped_column(String(2000))
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default=DEFAULT_CURRENCY, server_default=DEFAULT_CURRENCY)
    created_at: Mapped[datetime] = _timestamp()
    updated_at: Mapped[datetime] = _timestamp()
