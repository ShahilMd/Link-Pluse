"""Add bio pages: profiles, blocks and page events.

A creator owns one public page, identified by a globally unique username.
The page is made of ordered blocks, and its views and block taps are
recorded in their own event table so the link analytics stay independent
(DATABASE_SCHEMA.md revision 05).

Revision ID: 20261123_05
Revises: 20261123_04
Create Date: 2026-11-24
"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "20261123_05"
down_revision: str | Sequence[str] | None = "20261123_04"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create the bio page tables."""
    # Usernames are case insensitive, because a creator who shares
    # "lnkpls.me/@Shahil" must land on the same page as "@shahil".
    op.execute("CREATE EXTENSION IF NOT EXISTS citext")

    op.create_table(
        "bio_profiles",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("owner_id", sa.Uuid(), nullable=False),
        sa.Column("username", postgresql.CITEXT(), nullable=False),
        sa.Column("display_name", sa.String(length=60), nullable=True),
        sa.Column("bio", sa.String(length=160), nullable=True),
        sa.Column("avatar_url", sa.Text(), nullable=True),
        sa.Column(
            "social_icons",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "theme",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{\"preset\": \"midnight\", \"overrides\": {}}'::jsonb"),
            nullable=False,
        ),
        sa.Column("seo_title", sa.String(length=70), nullable=True),
        sa.Column("seo_description", sa.String(length=160), nullable=True),
        sa.Column(
            "status",
            sa.String(length=16),
            server_default=sa.text("'draft'"),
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
        sa.ForeignKeyConstraint(
            ["owner_id"],
            ["users.id"],
            name="fk_bio_profiles_owner_id_users",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    # One page per account in v2.
    op.create_index(
        "ix_bio_profiles_owner_id", "bio_profiles", ["owner_id"], unique=True
    )
    # The username is the public address, so it is unique across all pages.
    op.create_index(
        "ix_bio_profiles_username", "bio_profiles", ["username"], unique=True
    )

    op.create_table(
        "bio_blocks",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("profile_id", sa.Integer(), nullable=False),
        sa.Column("type", sa.String(length=24), nullable=False),
        sa.Column("sort_order", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("title", sa.String(length=120), nullable=True),
        sa.Column("url", sa.Text(), nullable=True),
        sa.Column("short_link_id", sa.Integer(), nullable=True),
        sa.Column(
            "payload",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "is_visible",
            sa.Boolean(),
            server_default=sa.text("true"),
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
        sa.CheckConstraint(
            "sort_order >= 0",
            name="ck_bio_blocks_sort_order_non_negative",
        ),
        # A clickable block points at one destination and only one: a block
        # either carries its own url or references a smart link, never both.
        sa.CheckConstraint(
            "NOT (url IS NOT NULL AND short_link_id IS NOT NULL)",
            name="ck_bio_blocks_url_xor_short_link",
        ),
        sa.ForeignKeyConstraint(
            ["profile_id"],
            ["bio_profiles.id"],
            name="fk_bio_blocks_profile_id_bio_profiles",
            ondelete="CASCADE",
        ),
        # A deleted smart link must not leave a dead button behind: the
        # reference is nulled and the block hides itself.
        sa.ForeignKeyConstraint(
            ["short_link_id"],
            ["short_links.id"],
            name="fk_bio_blocks_short_link_id_short_links",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_bio_blocks_profile_id_sort_order",
        "bio_blocks",
        ["profile_id", "sort_order"],
        unique=False,
    )
    op.create_index(
        "ix_bio_blocks_short_link_id", "bio_blocks", ["short_link_id"], unique=False
    )
    # The social row can be placed once per page (BIO_PAGES.md 2.2). The
    # database enforces it so two concurrent creates cannot both win.
    op.create_index(
        "uq_bio_blocks_single_social_row",
        "bio_blocks",
        ["profile_id"],
        unique=True,
        postgresql_where=sa.text("type = 'social_icons'"),
    )

    # When a smart link is deleted its reference is nulled by the foreign
    # key. A block with no destination must never render as a dead button,
    # so the same write hides it (BIO_PAGES.md 8).
    op.execute(
        """
        CREATE OR REPLACE FUNCTION bio_blocks_hide_orphaned_reference()
        RETURNS trigger AS $$
        BEGIN
            IF NEW.short_link_id IS NULL AND NEW.type = 'smart_link_ref' THEN
                NEW.is_visible := false;
            END IF;

            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_bio_blocks_hide_orphaned_reference
        BEFORE UPDATE OF short_link_id ON bio_blocks
        FOR EACH ROW
        EXECUTE FUNCTION bio_blocks_hide_orphaned_reference()
        """
    )

    op.create_table(
        "bio_page_events",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("bio_profile_id", sa.Integer(), nullable=False),
        sa.Column("block_id", sa.Integer(), nullable=True),
        sa.Column("event_type", sa.String(length=16), nullable=False),
        sa.Column(
            "occurred_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("referrer_host", sa.String(length=253), nullable=True),
        sa.Column("device_type", sa.String(length=24), nullable=True),
        sa.Column("os", sa.String(length=24), nullable=True),
        sa.Column("source_app", sa.String(length=24), nullable=True),
        sa.Column("country", sa.String(length=2), nullable=True),
        sa.Column(
            "is_bot",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["bio_profile_id"],
            ["bio_profiles.id"],
            name="fk_bio_page_events_bio_profile_id_bio_profiles",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["block_id"],
            ["bio_blocks.id"],
            name="fk_bio_page_events_block_id_bio_blocks",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_bio_page_events_bio_profile_id_occurred_at",
        "bio_page_events",
        ["bio_profile_id", "occurred_at"],
        unique=False,
    )
    op.create_index(
        "ix_bio_page_events_block_id", "bio_page_events", ["block_id"], unique=False
    )


def downgrade() -> None:
    """Remove the bio page tables.

    The citext extension is left in place: other schemas may depend on it
    and dropping an extension is not a revision's business.
    """
    op.execute(
        "DROP TRIGGER IF EXISTS trg_bio_blocks_hide_orphaned_reference ON bio_blocks"
    )
    op.execute("DROP FUNCTION IF EXISTS bio_blocks_hide_orphaned_reference()")

    op.drop_index("ix_bio_page_events_block_id", table_name="bio_page_events")
    op.drop_index(
        "ix_bio_page_events_bio_profile_id_occurred_at",
        table_name="bio_page_events",
    )
    op.drop_table("bio_page_events")

    op.drop_index("uq_bio_blocks_single_social_row", table_name="bio_blocks")
    op.drop_index("ix_bio_blocks_short_link_id", table_name="bio_blocks")
    op.drop_index("ix_bio_blocks_profile_id_sort_order", table_name="bio_blocks")
    op.drop_table("bio_blocks")

    op.drop_index("ix_bio_profiles_username", table_name="bio_profiles")
    op.drop_index("ix_bio_profiles_owner_id", table_name="bio_profiles")
    op.drop_table("bio_profiles")
