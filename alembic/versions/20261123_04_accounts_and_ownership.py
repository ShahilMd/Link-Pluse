"""Add accounts and link ownership.

The auth server owns identity. This revision adds the local mirror of an
account and the owner reference on every link.

Revision ID: 20261123_04
Revises: 20261123_03
Create Date: 2026-11-23
"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa


revision: str = "20261123_04"
down_revision: str | Sequence[str] | None = "20261123_03"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create the account table and add link ownership."""
    op.create_table(
        "users",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("auth_user_id", sa.String(length=128), nullable=False),
        sa.Column("email", sa.String(length=320), nullable=False),
        sa.Column("display_name", sa.String(length=120), nullable=True),
        sa.Column(
            "plan",
            sa.String(length=16),
            server_default=sa.text("'free'"),
            nullable=False,
        ),
        sa.Column(
            "status",
            sa.String(length=16),
            server_default=sa.text("'active'"),
            nullable=False,
        ),
        sa.Column(
            "email_verified",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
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
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_users_auth_user_id", "users", ["auth_user_id"], unique=True
    )
    op.create_index("ix_users_email", "users", ["email"], unique=False)

    # The links that existed before accounts did keep a null owner. They
    # are never listed for any account and are not granted to one.
    op.add_column("short_links", sa.Column("owner_id", sa.Uuid(), nullable=True))
    op.create_foreign_key(
        "fk_short_links_owner_id_users",
        "short_links",
        "users",
        ["owner_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_index(
        "ix_short_links_owner_id", "short_links", ["owner_id"], unique=False
    )


def downgrade() -> None:
    """Remove link ownership and the account table."""
    op.drop_index("ix_short_links_owner_id", table_name="short_links")
    op.drop_constraint("fk_short_links_owner_id_users", "short_links", type_="foreignkey")
    op.drop_column("short_links", "owner_id")

    op.drop_index("ix_users_email", table_name="users")
    op.drop_index("ix_users_auth_user_id", table_name="users")
    op.drop_table("users")
