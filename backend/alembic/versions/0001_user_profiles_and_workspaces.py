"""Create user profiles and private workspaces.

Revision ID: 0001_profiles_workspaces
Revises:
Create Date: 2026-12-08

This migration references auth.users. It does not create, alter, or drop
Supabase-managed authentication tables, and it does not modify their rows.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0001_profiles_workspaces"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_UPDATED_AT_FUNCTION = """
CREATE OR REPLACE FUNCTION ledgerguard_set_updated_at()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    NEW.updated_at = now();
    RETURN NEW;
END;
$$;
"""

_PROFILE_POLICIES = """
ALTER TABLE user_profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE user_profiles FORCE ROW LEVEL SECURITY;

CREATE POLICY user_profiles_select_own ON user_profiles
    FOR SELECT TO authenticated
    USING (id = auth.uid());

CREATE POLICY user_profiles_insert_own ON user_profiles
    FOR INSERT TO authenticated
    WITH CHECK (id = auth.uid());

CREATE POLICY user_profiles_update_own ON user_profiles
    FOR UPDATE TO authenticated
    USING (id = auth.uid())
    WITH CHECK (id = auth.uid());

CREATE POLICY user_profiles_delete_own ON user_profiles
    FOR DELETE TO authenticated
    USING (id = auth.uid());

REVOKE ALL ON TABLE user_profiles FROM PUBLIC;
REVOKE ALL ON TABLE user_profiles FROM anon;
REVOKE ALL ON TABLE user_profiles FROM authenticated;
REVOKE TRUNCATE, TRIGGER, REFERENCES ON TABLE user_profiles FROM service_role;
GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE user_profiles TO authenticated;
"""

_WORKSPACE_POLICIES = """
ALTER TABLE workspaces ENABLE ROW LEVEL SECURITY;
ALTER TABLE workspaces FORCE ROW LEVEL SECURITY;

CREATE POLICY workspaces_select_own ON workspaces
    FOR SELECT TO authenticated
    USING (owner_id = auth.uid());

CREATE POLICY workspaces_insert_own ON workspaces
    FOR INSERT TO authenticated
    WITH CHECK (owner_id = auth.uid());

CREATE POLICY workspaces_update_own ON workspaces
    FOR UPDATE TO authenticated
    USING (owner_id = auth.uid())
    WITH CHECK (owner_id = auth.uid());

CREATE POLICY workspaces_delete_own ON workspaces
    FOR DELETE TO authenticated
    USING (owner_id = auth.uid());

REVOKE ALL ON TABLE workspaces FROM PUBLIC;
REVOKE ALL ON TABLE workspaces FROM anon;
REVOKE ALL ON TABLE workspaces FROM authenticated;
REVOKE TRUNCATE, TRIGGER, REFERENCES ON TABLE workspaces FROM service_role;
GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE workspaces TO authenticated;
"""


def upgrade() -> None:
    op.execute(_UPDATED_AT_FUNCTION)
    op.create_table(
        "user_profiles",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("display_name", sa.String(length=120), nullable=True),
        sa.Column("avatar_url", sa.String(length=2048), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["id"],
            ["auth.users.id"],
            name="user_profiles_id_fkey",
            ondelete="CASCADE",
        ),
        sa.CheckConstraint(
            "display_name IS NULL OR char_length(btrim(display_name)) > 0",
            name="user_profiles_display_name_not_blank",
        ),
        sa.CheckConstraint(
            "avatar_url IS NULL OR char_length(btrim(avatar_url)) > 0",
            name="user_profiles_avatar_url_not_blank",
        ),
        sa.PrimaryKeyConstraint("id", name="user_profiles_pkey"),
    )
    op.execute(
        """
        CREATE TRIGGER user_profiles_set_updated_at
        BEFORE UPDATE ON user_profiles
        FOR EACH ROW
        EXECUTE FUNCTION ledgerguard_set_updated_at();
        """
    )
    op.execute(_PROFILE_POLICIES)
    op.create_table(
        "workspaces",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("owner_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("description", sa.String(length=2000), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["owner_id"],
            ["user_profiles.id"],
            name="workspaces_owner_id_fkey",
            ondelete="CASCADE",
        ),
        sa.CheckConstraint(
            "char_length(btrim(name)) > 0",
            name="workspaces_name_not_blank",
        ),
        sa.CheckConstraint(
            "description IS NULL OR char_length(btrim(description)) > 0",
            name="workspaces_description_not_blank",
        ),
        sa.PrimaryKeyConstraint("id", name="workspaces_pkey"),
        sa.UniqueConstraint("owner_id", "name", name="workspaces_owner_name_unique"),
    )
    op.create_index("workspaces_owner_id_idx", "workspaces", ["owner_id"])
    op.execute(
        """
        CREATE TRIGGER workspaces_set_updated_at
        BEFORE UPDATE ON workspaces
        FOR EACH ROW
        EXECUTE FUNCTION ledgerguard_set_updated_at();
        """
    )
    op.execute(_WORKSPACE_POLICIES)


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS workspaces_set_updated_at ON workspaces")
    op.drop_index("workspaces_owner_id_idx", table_name="workspaces")
    op.drop_table("workspaces")
    op.execute("DROP TRIGGER IF EXISTS user_profiles_set_updated_at ON user_profiles")
    op.drop_table("user_profiles")
    op.execute("DROP FUNCTION IF EXISTS ledgerguard_set_updated_at()")
