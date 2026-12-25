"""Revoke leftover service-role privileges on usage counters.

Revision ID: 0004_usage_permissions
Revises: 0003_usage

This revision changes grants only. It does not alter usage_limits rows,
columns, or Row Level Security.
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0004_usage_permissions"
down_revision: str | None = "0003_usage"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("REVOKE TRUNCATE, TRIGGER, REFERENCES ON TABLE usage_limits FROM service_role")


def downgrade() -> None:
    op.execute("GRANT TRUNCATE, TRIGGER, REFERENCES ON TABLE usage_limits TO service_role")
