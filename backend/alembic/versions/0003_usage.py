"""Private counters shared by web and worker processes."""
from alembic import op
import sqlalchemy as sa

revision = "0003_usage"
down_revision = "0002_financial_workflow"


def upgrade():
    op.execute("REVOKE INSERT ON workspaces FROM authenticated")
    op.create_table("usage_limits", sa.Column("scope", sa.String(128), primary_key=True),
                    sa.Column("period", sa.BigInteger(), nullable=False),
                    sa.Column("used", sa.BigInteger(), nullable=False))
    op.execute("ALTER TABLE usage_limits ENABLE ROW LEVEL SECURITY")
    op.execute("REVOKE ALL ON usage_limits FROM PUBLIC, anon, authenticated")


def downgrade():
    op.execute("GRANT INSERT ON workspaces TO authenticated")
    op.drop_table("usage_limits")
