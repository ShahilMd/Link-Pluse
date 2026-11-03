"""Create the initial LinkPulse schema.

Revision ID: 20261025_01
Revises:
Create Date: 2026-10-25
"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa


revision: str = "20261025_01"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create link and click-event tables."""
    op.create_table(
        "short_links",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("original_url", sa.Text(), nullable=False),
        sa.Column("short_code", sa.String(length=12), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_short_links_id", "short_links", ["id"], unique=False)
    op.create_index(
        "ix_short_links_short_code",
        "short_links",
        ["short_code"],
        unique=True,
    )

    op.create_table(
        "click_events",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("short_link_id", sa.Integer(), nullable=False),
        sa.Column(
            "clicked_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("referrer", sa.Text(), nullable=True),
        sa.Column("user_agent", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(
            ["short_link_id"],
            ["short_links.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_click_events_short_link_id",
        "click_events",
        ["short_link_id"],
        unique=False,
    )


def downgrade() -> None:
    """Remove link and click-event tables."""
    op.drop_index("ix_click_events_short_link_id", table_name="click_events")
    op.drop_table("click_events")
    op.drop_index("ix_short_links_short_code", table_name="short_links")
    op.drop_index("ix_short_links_id", table_name="short_links")
    op.drop_table("short_links")
