"""Add campaigns and the link lifecycle columns.

A creator groups links into campaigns (FR-07) and can edit, disable and
delete a link (FR-05). Every click also records the campaign its link
belonged to at click time as a snapshot; MVP campaign reports group by
the link's current membership instead, explicitly labeled (FR-07, D-06).
The two plain timestamp indexes serve the 90-day retention job
(ANALYTICS_SPEC.md 7).

Revision ID: 20261204_06
Revises: 20261123_05
Create Date: 2026-12-04
"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa


revision: str = "20261204_06"
down_revision: str | Sequence[str] | None = "20261123_05"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create campaigns, add the lifecycle columns and the indexes."""
    op.create_table(
        "campaigns",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("owner_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=80), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["owner_id"],
            ["users.id"],
            name="fk_campaigns_owner_id_users",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        # A campaign name is unique per owner, decided by the database so
        # two concurrent creates cannot both win.
        sa.UniqueConstraint(
            "owner_id",
            "name",
            name="uq_campaigns_owner_id_name",
        ),
    )
    op.create_index("ix_campaigns_owner_id", "campaigns", ["owner_id"], unique=False)

    # Link lifecycle (FR-05/FR-07): grouping, a display title, and the
    # active/disabled/deleted state. Deleting a campaign ungroups its
    # links without touching them.
    op.add_column(
        "short_links",
        sa.Column("campaign_id", sa.Integer(), nullable=True),
    )
    op.create_foreign_key(
        "fk_short_links_campaign_id_campaigns",
        "short_links",
        "campaigns",
        ["campaign_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index(
        "ix_short_links_campaign_id", "short_links", ["campaign_id"], unique=False
    )
    op.add_column("short_links", sa.Column("title", sa.String(length=120), nullable=True))
    op.add_column(
        "short_links",
        sa.Column(
            "status",
            sa.String(length=16),
            server_default=sa.text("'active'"),
            nullable=False,
        ),
    )
    op.create_check_constraint(
        "ck_short_links_status",
        "short_links",
        "status IN ('active', 'disabled', 'deleted')",
    )
    op.add_column(
        "short_links",
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )
    op.add_column(
        "short_links",
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
    )

    # Denormalized snapshot: the campaign the link belonged to when the
    # tap was recorded. No foreign key on purpose — deleting a campaign
    # must not erase the history already recorded against it.
    op.add_column(
        "click_events",
        sa.Column("campaign_id", sa.Integer(), nullable=True),
    )
    op.create_index(
        "ix_click_events_campaign_id_clicked_at",
        "click_events",
        ["campaign_id", "clicked_at"],
        unique=False,
    )

    # Retention job access path: both event tables are purged by an age
    # range that is not prefixed by the owning id.
    op.create_index(
        "ix_click_events_clicked_at", "click_events", ["clicked_at"], unique=False
    )
    op.create_index(
        "ix_bio_page_events_occurred_at",
        "bio_page_events",
        ["occurred_at"],
        unique=False,
    )


def downgrade() -> None:
    """Remove the indexes, the lifecycle columns and the campaigns table."""
    op.drop_index("ix_bio_page_events_occurred_at", table_name="bio_page_events")
    op.drop_index("ix_click_events_clicked_at", table_name="click_events")
    op.drop_index(
        "ix_click_events_campaign_id_clicked_at", table_name="click_events"
    )
    op.drop_column("click_events", "campaign_id")

    op.drop_column("short_links", "deleted_at")
    op.drop_column("short_links", "updated_at")
    op.drop_constraint("ck_short_links_status", "short_links", type_="check")
    op.drop_column("short_links", "status")
    op.drop_column("short_links", "title")
    op.drop_index("ix_short_links_campaign_id", table_name="short_links")
    op.drop_constraint(
        "fk_short_links_campaign_id_campaigns",
        "short_links",
        type_="foreignkey",
    )
    op.drop_column("short_links", "campaign_id")

    op.drop_index("ix_campaigns_owner_id", table_name="campaigns")
    op.drop_table("campaigns")
