"""Make click events privacy safe.

Replaces the raw referrer and raw user agent columns with a sanitized
referrer hostname plus the parsed client facts the v2 analytics model needs
(PRD NFR-01). The raw user agent is dropped entirely.

Revision ID: 20261123_02
Revises: 20261025_01
Create Date: 2026-11-23
"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa


revision: str = "20261123_02"
down_revision: str | Sequence[str] | None = "20261025_01"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Add parsed click columns and drop the raw client strings."""
    op.add_column(
        "click_events",
        sa.Column("referrer_host", sa.String(length=253), nullable=True),
    )
    op.add_column(
        "click_events",
        sa.Column("device_type", sa.String(length=24), nullable=True),
    )
    op.add_column(
        "click_events",
        sa.Column("os", sa.String(length=24), nullable=True),
    )
    op.add_column(
        "click_events",
        sa.Column("browser", sa.String(length=24), nullable=True),
    )
    op.add_column(
        "click_events",
        sa.Column("source_app", sa.String(length=24), nullable=True),
    )
    op.add_column(
        "click_events",
        sa.Column("country", sa.String(length=2), nullable=True),
    )
    op.add_column(
        "click_events",
        sa.Column(
            "is_bot",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
    )
    op.add_column(
        "click_events",
        sa.Column(
            "deep_link_action",
            sa.String(length=24),
            nullable=False,
            server_default=sa.text("'none'"),
        ),
    )

    # Best effort backfill: keep only the hostname of the stored referrer.
    op.execute(
        """
        UPDATE click_events
        SET referrer_host = NULLIF(
            lower(
                split_part(
                    CASE
                        WHEN position('@' in split_part(split_part(referrer, '://', 2), '/', 1)) > 0
                            THEN split_part(split_part(split_part(referrer, '://', 2), '/', 1), '@', 2)
                        ELSE split_part(split_part(referrer, '://', 2), '/', 1)
                    END,
                    ':', 1
                )
            ),
            ''
        )
        WHERE referrer IS NOT NULL
        """
    )

    op.drop_column("click_events", "referrer")
    op.drop_column("click_events", "user_agent")

    op.create_index(
        "ix_click_events_short_link_id_clicked_at",
        "click_events",
        ["short_link_id", "clicked_at"],
        unique=False,
    )


def downgrade() -> None:
    """Restore the raw referrer and user agent columns."""
    op.drop_index("ix_click_events_short_link_id_clicked_at", table_name="click_events")

    op.add_column("click_events", sa.Column("referrer", sa.Text(), nullable=True))
    op.add_column("click_events", sa.Column("user_agent", sa.Text(), nullable=True))

    op.execute(
        """
        UPDATE click_events
        SET referrer = referrer_host
        WHERE referrer_host IS NOT NULL
        """
    )

    op.drop_column("click_events", "deep_link_action")
    op.drop_column("click_events", "is_bot")
    op.drop_column("click_events", "country")
    op.drop_column("click_events", "source_app")
    op.drop_column("click_events", "browser")
    op.drop_column("click_events", "os")
    op.drop_column("click_events", "device_type")
    op.drop_column("click_events", "referrer_host")
