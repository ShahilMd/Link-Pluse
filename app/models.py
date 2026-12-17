import uuid
from datetime import datetime
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Index,
    Integer,
    LargeBinary,
    Text,
    String,
    UniqueConstraint,
    Uuid,
    func,
    ForeignKey,
    text,
)
from sqlalchemy.dialects.postgresql import CITEXT, JSONB
from sqlalchemy.orm import Mapped, mapped_column,relationship

from app.database import Base

class User(Base):
    """The local mirror of an authenticated creator.

    Identity, credentials and sessions live in the auth server. This table
    holds only what the product itself needs, so a foreign key can point at
    an owner.
    """

    __tablename__ = "users"

    workspace_preferences: Mapped[dict | None] = mapped_column(JSONB)

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4,
    )

    # The identifier issued by the auth server.
    auth_user_id: Mapped[str] = mapped_column(
        String(128),
        unique=True,
        index=True,
        nullable=False,
    )

    email: Mapped[str] = mapped_column(
        String(320),
        index=True,
        nullable=False,
    )

    display_name: Mapped[str | None] = mapped_column(
        String(120),
        nullable=True,
    )

    plan: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        server_default="free",
    )

    # active | suspended | deleted
    status: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        server_default="active",
    )

    email_verified: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        server_default="false",
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )


class Campaign(Base):
    """A named group of links that one creator owns (FR-07).

    Deleting a campaign ungroups its links; the foreign key on
    ``short_links.campaign_id`` sets the reference to NULL.
    """

    __tablename__ = "campaigns"

    __table_args__ = (
        UniqueConstraint("owner_id", "name", name="uq_campaigns_owner_id_name"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)

    owner_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    name: Mapped[str] = mapped_column(
        String(80),
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )


class ShortLink(Base):
    __tablename__ = "short_links"

    id: Mapped[int] = mapped_column(
        primary_key= True,
        index= True,
    )
    
    original_url: Mapped[str] = mapped_column(
        Text,
        nullable= False,
    )
    
    short_code: Mapped[str] = mapped_column(
        String(12),
        unique= True,
        index= True,
        nullable= False,
    )

    # The owner of the link. Nullable only for the links that existed
    # before accounts did; they are never listed for any account.
    owner_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )

    # The campaign this link belongs to right now. NULL = ungrouped.
    campaign_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("campaigns.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    # A display title for the dashboard; NULL falls back to the host.
    title: Mapped[str | None] = mapped_column(
        String(120),
        nullable=True,
    )

    # active | disabled | deleted — only an active link serves a
    # redirect; disabled and deleted answer the generic public 404.
    status: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        server_default="active",
    )

    # Set when the link is soft deleted, before a later hard purge.
    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    
    # Whether this link may be opened in the destination app.
    deep_link_enabled: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        server_default="true",
    )

    # Link preview metadata used when a chat app unfurls the link.
    og_title: Mapped[str | None] = mapped_column(
        String(200),
        nullable=True,
    )

    og_description: Mapped[str | None] = mapped_column(
        String(300),
        nullable=True,
    )

    og_image: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )
    
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable= False,
        server_default=func.now()
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    click_events: Mapped[list["ClickEvents"]] = relationship(
        back_populates="short_link",
        cascade="all, delete-orphan"
    )
    
    
class ClickEvents(Base):
        __tablename__ = "click_events"

        __table_args__ = (
            Index(
                "ix_click_events_short_link_id_clicked_at",
                "short_link_id",
                "clicked_at",
            ),
            # Campaign reports read by click-time attribution, and the
            # retention job purges by age alone.
            Index(
                "ix_click_events_campaign_id_clicked_at",
                "campaign_id",
                "clicked_at",
            ),
            Index("ix_click_events_clicked_at", "clicked_at"),
        )
        
        id:Mapped[int] = mapped_column(
            primary_key= True
        )
        
        short_link_id: Mapped[int] = mapped_column(
            ForeignKey("short_links.id", ondelete="CASCADE"),
            nullable= False,
            index= True
        )
        
        clicked_at: Mapped[datetime] = mapped_column(
            DateTime(timezone=True),
            server_default=func.now(),
            nullable=False,
        )

        # Only the referrer hostname is stored. Paths, query strings and
        # credentials are dropped before persistence (PRD NFR-01).
        referrer_host: Mapped[str | None] = mapped_column(
            String(253),
            nullable=True,
        )

        # Parsed client facts. The raw user agent is never stored.
        device_type: Mapped[str | None] = mapped_column(
            String(24),
            nullable=True,
        )

        os: Mapped[str | None] = mapped_column(
            String(24),
            nullable=True,
        )

        browser: Mapped[str | None] = mapped_column(
            String(24),
            nullable=True,
        )

        # The app the tap came from, for example "instagram".
        source_app: Mapped[str | None] = mapped_column(
            String(24),
            nullable=True,
        )

        country: Mapped[str | None] = mapped_column(
            String(2),
            nullable=True,
        )

        is_bot: Mapped[bool] = mapped_column(
            Boolean,
            nullable=False,
            server_default="false",
        )

        # none | android_intent | ios_interstitial | interstitial_tap |
        # web_fallback
        deep_link_action: Mapped[str] = mapped_column(
            String(24),
            nullable=False,
            server_default="none",
        )

        # The campaign the link belonged to when this tap was recorded.
        # A plain snapshot with no foreign key: deleting a campaign must
        # not erase the history already recorded against it.
        campaign_id: Mapped[int | None] = mapped_column(
            Integer,
            nullable=True,
        )

        short_link: Mapped["ShortLink"] = relationship(
            back_populates="click_events",
        )


class BioProfile(Base):
    """The public page a creator owns.

    One account owns one page in v2. The username is the public address,
    so the database — not an application pre-check — decides who wins a
    claim (DATABASE_SCHEMA.md section 2, invariant 2).
    """

    __tablename__ = "bio_profiles"

    id: Mapped[int] = mapped_column(primary_key=True)

    owner_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )

    # citext so "@Shahil" and "@shahil" are the same page.
    username: Mapped[str] = mapped_column(
        CITEXT,
        unique=True,
        index=True,
        nullable=False,
    )

    display_name: Mapped[str | None] = mapped_column(String(60), nullable=True)
    bio: Mapped[str | None] = mapped_column(String(160), nullable=True)
    avatar_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    header: Mapped[dict | None] = mapped_column(JSONB)

    social_icons: Mapped[list[dict]] = mapped_column(
        JSONB,
        nullable=False,
        server_default="[]",
    )

    theme: Mapped[dict] = mapped_column(
        JSONB,
        nullable=False,
        server_default='{"preset": "midnight", "overrides": {}}',
    )

    seo_title: Mapped[str | None] = mapped_column(String(70), nullable=True)
    seo_description: Mapped[str | None] = mapped_column(String(160), nullable=True)

    # draft | published
    status: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        server_default="draft",
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    blocks: Mapped[list["BioBlock"]] = relationship(
        back_populates="profile",
        cascade="all, delete-orphan",
        order_by="BioBlock.sort_order",
    )


class BioBlock(Base):
    """One row of a public page: a link, a heading, a video, and so on."""

    __tablename__ = "bio_blocks"

    __table_args__ = (
        Index("ix_bio_blocks_profile_id_sort_order", "profile_id", "sort_order"),
        Index(
            "uq_bio_blocks_single_social_row",
            "profile_id",
            unique=True,
            postgresql_where=text("type = 'social_icons'"),
        ),
        CheckConstraint(
            "sort_order >= 0",
            name="ck_bio_blocks_sort_order_non_negative",
        ),
        CheckConstraint(
            "NOT (url IS NOT NULL AND short_link_id IS NOT NULL)",
            name="ck_bio_blocks_url_xor_short_link",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)

    profile_id: Mapped[int] = mapped_column(
        ForeignKey("bio_profiles.id", ondelete="CASCADE"),
        nullable=False,
    )

    # link | smart_link_ref | header | text | image | video_embed |
    # social_icons | divider
    type: Mapped[str] = mapped_column(String(24), nullable=False)

    # Dense ordering inside one page, maintained by the reorder endpoint.
    sort_order: Mapped[int] = mapped_column(nullable=False, server_default="0")

    title: Mapped[str | None] = mapped_column(String(120), nullable=True)
    url: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Set for a block that points at a smart link, so the block inherits the
    # deep link engine and the link's own analytics.
    short_link_id: Mapped[int | None] = mapped_column(
        ForeignKey("short_links.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    payload: Mapped[dict] = mapped_column(
        JSONB,
        nullable=False,
        server_default="{}",
    )

    is_visible: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        server_default="true",
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    profile: Mapped["BioProfile"] = relationship(back_populates="blocks")


class BioPageEvent(Base):
    """One view or one block tap on a public page.

    Only parsed client facts are stored. The raw user agent and the IP
    address never reach this table (PRD NFR-01).
    """

    __tablename__ = "bio_page_events"

    __table_args__ = (
        Index(
            "ix_bio_page_events_bio_profile_id_occurred_at",
            "bio_profile_id",
            "occurred_at",
        ),
        # The retention job purges by age alone, without the owner prefix.
        Index("ix_bio_page_events_occurred_at", "occurred_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)

    bio_profile_id: Mapped[int] = mapped_column(
        ForeignKey("bio_profiles.id", ondelete="CASCADE"),
        nullable=False,
    )

    block_id: Mapped[int | None] = mapped_column(
        ForeignKey("bio_blocks.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    # page_view | block_click
    event_type: Mapped[str] = mapped_column(String(16), nullable=False)

    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    referrer_host: Mapped[str | None] = mapped_column(String(253), nullable=True)
    device_type: Mapped[str | None] = mapped_column(String(24), nullable=True)
    os: Mapped[str | None] = mapped_column(String(24), nullable=True)
    source_app: Mapped[str | None] = mapped_column(String(24), nullable=True)
    country: Mapped[str | None] = mapped_column(String(2), nullable=True)

    is_bot: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        server_default="false",
    )


class BioMedia(Base):
    __tablename__ = "bio_media"
    __table_args__ = (
        CheckConstraint(
            "(content IS NULL) <> (cloudinary_url IS NULL)",
            name="ck_bio_media_single_storage",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    owner_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), index=True,
    )
    content_type: Mapped[str] = mapped_column(String(16))
    content: Mapped[bytes | None] = mapped_column(LargeBinary)
    cloudinary_url: Mapped[str | None] = mapped_column(Text)


class BioFormSubmission(Base):
    __tablename__ = "bio_form_submissions"
    __table_args__ = (UniqueConstraint("block_id", "email", name="uq_bio_form_email"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    block_id: Mapped[int] = mapped_column(ForeignKey("bio_blocks.id", ondelete="CASCADE"))
    email: Mapped[str] = mapped_column(String(254))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
