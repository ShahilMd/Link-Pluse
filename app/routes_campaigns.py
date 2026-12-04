"""Campaign grouping for smart links (FR-07, API_SPEC.md section 4).

A campaign is a named group one creator owns. Deleting it leaves every
link available and ungrouped: the foreign key on ``short_links``
sets the reference to NULL, so no link is ever lost with its group.
"""

import logging
import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.auth.deps import get_current_user
from app.auth.tokens import AuthenticatedUser
from app.database import get_db
from app.models import Campaign

logger = logging.getLogger(__name__)

campaigns_router = APIRouter(
    prefix="/api/v1/campaigns",
    tags=["Campaigns"],
)


class CampaignCreate(BaseModel):
    """The body of a campaign create: a name, unique per owner."""

    name: str = Field(min_length=1, max_length=80)

    @field_validator("name")
    @classmethod
    def strip_blank_names(cls, value: str) -> str:
        value = value.strip()

        if not value:
            raise ValueError("A campaign needs a name.")

        return value


class CampaignPatch(BaseModel):
    """A rename. Only ``name`` is editable."""

    name: str = Field(min_length=1, max_length=80)

    @field_validator("name")
    @classmethod
    def strip_blank_names(cls, value: str) -> str:
        value = value.strip()

        if not value:
            raise ValueError("A campaign needs a name.")

        return value


class CampaignOut(BaseModel):
    """One campaign as the dashboard sees it."""

    id: int
    name: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


def owned_campaign_or_404(db: Session, campaign_id: int, owner_id: str) -> Campaign:
    """Fetch one campaign of this creator, or the generic 404.

    Shared with the campaign report route: a valid id that belongs to
    someone else is never authorization (ARCHITECTURE 5).
    """
    campaign = db.scalar(
        select(Campaign).where(
            Campaign.id == campaign_id,
            Campaign.owner_id == uuid.UUID(owner_id),
        )
    )

    if campaign is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Campaign not found.",
        )

    return campaign


def _require_verified(current_user: AuthenticatedUser) -> None:
    """Campaigns are part of the verified creator workflow (FR-01)."""
    if not current_user.email_verified:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Verify your email address before creating campaigns.",
        )


def _campaign_out(campaign: Campaign) -> CampaignOut:
    return CampaignOut(
        id=campaign.id,
        name=campaign.name,
        created_at=campaign.created_at,
    )


def _commit_or_409(db: Session, message: str) -> None:
    """Commit, mapping the unique-name collision to a clean 409."""
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=message,
        ) from None
    except SQLAlchemyError:
        db.rollback()
        logger.exception("Failed to persist campaign")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Could not save the campaign. Please retry.",
        )


@campaigns_router.post("", response_model=CampaignOut, status_code=status.HTTP_201_CREATED)
def create_campaign(
    payload: CampaignCreate,
    db: Session = Depends(get_db),
    current_user: AuthenticatedUser = Depends(get_current_user),
):
    """Create a campaign for the signed in creator (FR-07)."""
    _require_verified(current_user)

    campaign = Campaign(
        owner_id=uuid.UUID(current_user.id),
        name=payload.name,
    )
    db.add(campaign)

    # The unique (owner_id, name) constraint decides a race, so two
    # concurrent creates produce exactly one winner and one 409.
    _commit_or_409(db, "You already have a campaign with that name.")

    return _campaign_out(campaign)


@campaigns_router.get("", response_model=list[CampaignOut])
def list_campaigns(
    db: Session = Depends(get_db),
    current_user: AuthenticatedUser = Depends(get_current_user),
):
    """List the campaigns of the signed in creator."""
    campaigns = db.scalars(
        select(Campaign)
        .where(Campaign.owner_id == uuid.UUID(current_user.id))
        .order_by(Campaign.id)
    ).all()

    return [_campaign_out(campaign) for campaign in campaigns]


@campaigns_router.patch("/{campaign_id}", response_model=CampaignOut)
def rename_campaign(
    campaign_id: int,
    payload: CampaignPatch,
    db: Session = Depends(get_db),
    current_user: AuthenticatedUser = Depends(get_current_user),
):
    """Rename one campaign; the name stays unique per owner."""
    _require_verified(current_user)
    campaign = owned_campaign_or_404(db, campaign_id, current_user.id)
    campaign.name = payload.name

    _commit_or_409(db, "You already have a campaign with that name.")

    return _campaign_out(campaign)


@campaigns_router.delete("/{campaign_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_campaign(
    campaign_id: int,
    db: Session = Depends(get_db),
    current_user: AuthenticatedUser = Depends(get_current_user),
):
    """Delete a campaign; its links become ungrouped, never deleted."""
    _require_verified(current_user)
    campaign = owned_campaign_or_404(db, campaign_id, current_user.id)

    try:
        db.delete(campaign)
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        logger.exception("Failed to delete campaign %s", campaign_id)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Could not delete the campaign. Please retry.",
        )

    return Response(status_code=status.HTTP_204_NO_CONTENT)
