from datetime import datetime
from sqlalchemy import (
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

        referrer: Mapped[str | None] = mapped_column(
            Text,
            nullable=True,
        )

        user_agent: Mapped[str | None] = mapped_column(
            Text,
            nullable=True,
        )

        short_link: Mapped["ShortLink"] = relationship(
            back_populates="click_events",
        )