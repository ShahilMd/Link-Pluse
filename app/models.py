from datetime import datetime
from sqlalchemy import (
    Boolean,
    DateTime,
    Text,
    String,
    func,
    ForeignKey
)
from sqlalchemy.orm import Mapped, mapped_column,relationship

from app.database import Base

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
    
    click_events: Mapped[list["ClickEvents"]] = relationship(
        back_populates="short_link",
        cascade="all, delete-orphan"
    )
    
    
class ClickEvents(Base):
        __tablename__ = "click_events"
        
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

        short_link: Mapped["ShortLink"] = relationship(
            back_populates="click_events",
        )
