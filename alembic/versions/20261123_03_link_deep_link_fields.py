"""Add the deep link and link preview fields to short links.

Revision ID: 20261123_03
Revises: 20261123_02
Create Date: 2026-11-23
"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa


revision: str = "20261123_03"
down_revision: str | Sequence[str] | None = "20261123_02"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Add the deep link switch and the link preview metadata."""
    op.add_column(
        "short_links",
        sa.Column(
            "deep_link_enabled",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("true"),
        ),
    )
    op.add_column(
        "short_links",
        sa.Column("og_title", sa.String(length=200), nullable=True),
    )
    op.add_column(
        "short_links",
        sa.Column("og_description", sa.String(length=300), nullable=True),
    )
    op.add_column(
        "short_links",
        sa.Column("og_image", sa.Text(), nullable=True),
    )


def downgrade() -> None:
    """Remove the deep link switch and the link preview metadata."""
    op.drop_column("short_links", "og_image")
    op.drop_column("short_links", "og_description")
    op.drop_column("short_links", "og_title")
    op.drop_column("short_links", "deep_link_enabled")
