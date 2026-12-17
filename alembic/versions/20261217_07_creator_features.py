"""Persist bio headers, images, form submissions, and workspace preferences."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "20261217_07"
down_revision = "20261204_06"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("bio_profiles", sa.Column("header", JSONB(), nullable=True))
    op.add_column("users", sa.Column("workspace_preferences", JSONB(), nullable=True))
    op.create_table(
        "bio_media",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("owner_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("content_type", sa.String(16), nullable=False),
        sa.Column("content", sa.LargeBinary(), nullable=False),
    )
    op.create_index("ix_bio_media_owner_id", "bio_media", ["owner_id"])
    op.create_table(
        "bio_form_submissions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("block_id", sa.Integer(), sa.ForeignKey("bio_blocks.id", ondelete="CASCADE"), nullable=False),
        sa.Column("email", sa.String(254), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("block_id", "email", name="uq_bio_form_email"),
    )


def downgrade() -> None:
    op.drop_table("bio_form_submissions")
    op.drop_table("bio_media")
    op.drop_column("users", "workspace_preferences")
    op.drop_column("bio_profiles", "header")
