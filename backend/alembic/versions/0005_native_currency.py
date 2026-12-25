"""Add default, workspace, and dataset currency.

Revision ID: 0005_native_currency
Revises: 0004_usage_permissions

Existing users, workspaces, and datasets default to USD. Financial records,
allocations, hashes, reviews, and audit rows are not rewritten. Downgrade
drops only the new columns.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0005_native_currency"
down_revision: str | None = "0004_usage_permissions"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_CODES = "('USD', 'INR', 'EUR', 'GBP', 'AED', 'SGD', 'CAD', 'AUD')"


def upgrade() -> None:
    op.add_column(
        "user_profiles",
        sa.Column("default_currency", sa.String(length=3), nullable=False, server_default="USD"),
    )
    op.create_check_constraint(
        "user_profiles_default_currency",
        "user_profiles",
        f"default_currency IN {_CODES}",
    )
    op.add_column(
        "workspaces",
        sa.Column("currency", sa.String(length=3), nullable=False, server_default="USD"),
    )
    op.create_check_constraint("workspaces_currency", "workspaces", f"currency IN {_CODES}")
    op.add_column(
        "financial_datasets",
        sa.Column("currency", sa.String(length=3), nullable=False, server_default="USD"),
    )
    op.create_check_constraint(
        "financial_datasets_currency",
        "financial_datasets",
        f"currency IN {_CODES}",
    )
    op.execute(
        """
        UPDATE financial_datasets AS dataset
        SET currency = workspace.currency
        FROM workspaces AS workspace
        WHERE dataset.workspace_id = workspace.id
        """
    )
    op.drop_constraint("financial_records_currency", "financial_records", type_="check")
    op.create_check_constraint("financial_records_currency", "financial_records", f"currency IN {_CODES}")


def downgrade() -> None:
    op.drop_constraint("financial_records_currency", "financial_records", type_="check")
    op.create_check_constraint(
        "financial_records_currency",
        "financial_records",
        "currency ~ '^[A-Z]{3}$'",
    )
    op.drop_constraint("financial_datasets_currency", "financial_datasets", type_="check")
    op.drop_column("financial_datasets", "currency")
    op.drop_constraint("workspaces_currency", "workspaces", type_="check")
    op.drop_column("workspaces", "currency")
    op.drop_constraint("user_profiles_default_currency", "user_profiles", type_="check")
    op.drop_column("user_profiles", "default_currency")
