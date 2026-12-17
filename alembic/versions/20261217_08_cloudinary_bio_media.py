"""Store Cloudinary URLs for new bio images and retain legacy image bytes."""

import sqlalchemy as sa
from alembic import op

revision = "20261217_08"
down_revision = "20261217_07"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("bio_media", sa.Column("cloudinary_url", sa.Text(), nullable=True))
    op.alter_column("bio_media", "content", existing_type=sa.LargeBinary(), nullable=True)
    op.create_check_constraint(
        "ck_bio_media_single_storage",
        "bio_media",
        "(content IS NULL) <> (cloudinary_url IS NULL)",
    )


def downgrade() -> None:
    # This also refuses to roll back if Cloudinary-only assets exist, preserving
    # their metadata until they have been backfilled or explicitly removed.
    op.alter_column("bio_media", "content", existing_type=sa.LargeBinary(), nullable=False)
    op.drop_constraint("ck_bio_media_single_storage", "bio_media", type_="check")
    op.drop_column("bio_media", "cloudinary_url")
