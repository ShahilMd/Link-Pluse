"""Campaign grouping for smart links (FR-07, API_SPEC.md section 4).

A campaign is a named group one creator owns. Deleting it leaves every
link available and ungrouped: the foreign key on ``short_links``
sets the reference to NULL, so no link is ever lost with its group.
"""

import logging
import uuid
from contextlib import contextmanager
from datetime import date, datetime
from typing import Annotated, Iterator

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Response, status
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.analytics import campaign_export, campaign_report, report_range
from app.analytics_csv import campaign_csv
from app.auth.deps import get_current_user
from app.auth.tokens import AuthenticatedUser
from app.database import get_db
from app.models import Campaign, ShortLink
from app.schemas import CampaignAnalyticsOut

logger = logging.getLogger(__name__)

campaigns_router = APIRouter(
    prefix="/api/v1/campaigns",
    tags=["Campaigns"],
)


LinkId = Annotated[int, Field(gt=0, le=2147483647)]


class CampaignCreate(BaseModel):
    """The body of a campaign create: a name, unique per owner."""

    name: str = Field(min_length=1, max_length=80)
    add_link_ids: list[LinkId] = Field(default_factory=list, max_length=10_000)

    @field_validator("name")
    @classmethod
    def strip_blank_names(cls, value: str) -> str:
        value = value.strip()

        if not value:
            raise ValueError("A campaign needs a name.")

        return value


class CampaignPatch(CampaignCreate):
    """Rename a campaign and apply membership changes in the same transaction."""

    remove_link_ids: list[LinkId] = Field(default_factory=list, max_length=10_000)


class CampaignOut(BaseModel):
    """One campaign as the dashboard sees it."""

    id: int
    name: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


def owned_campaign_or_404(db: Session, campaign_id: int, owner_id: str) -> Campaign:
    """Fetch one campaign of this creator, or the generic 404.

    A valid id that belongs to someone else is never authorization
    (ARCHITECTURE 5). The report query separately checks ownership within
    its aggregate statement snapshot.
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


def _save_campaign(
    db: Session, campaign: Campaign, add_ids: list[int], remove_ids: list[int],
) -> CampaignOut:
    add, remove = set(add_ids), set(remove_ids)
    ids = add | remove
    if add & remove or len(ids) != len(add_ids) + len(remove_ids) or len(ids) > 10_000:
        raise HTTPException(status_code=422, detail="Provide up to 10000 distinct link IDs.")

    try:
        db.flush()
        if ids:
            links = list(db.scalars(
                select(ShortLink)
                .where(
                    ShortLink.owner_id == campaign.owner_id,
                    ShortLink.id.in_(ids),
                    ShortLink.status != "deleted",
                )
                .order_by(ShortLink.id)
                .with_for_update(key_share=True)
            ))
            if len(links) != len(ids):
                raise HTTPException(status_code=404, detail="One or more links were not found.")
            if any(link.id in remove and link.campaign_id != campaign.id for link in links):
                raise HTTPException(status_code=409, detail="Campaign membership changed. Reload before saving.")
            for link in links:
                link.campaign_id = campaign.id if link.id in add else None
        result = _campaign_out(campaign)
        db.commit()
        return result
    except HTTPException:
        db.rollback()
        raise
    except IntegrityError as error:
        db.rollback()
        if getattr(getattr(error.orig, "diag", None), "constraint_name", None) == "uq_campaigns_owner_id_name":
            raise HTTPException(
                status_code=409, detail="You already have a campaign with that name.",
            ) from error
        logger.exception("Failed to persist campaign")
        raise HTTPException(status_code=503, detail="Could not save the campaign. Please retry.") from error
    except SQLAlchemyError as error:
        db.rollback()
        logger.exception("Failed to persist campaign")
        raise HTTPException(status_code=503, detail="Could not save the campaign. Please retry.") from error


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

    return _save_campaign(db, campaign, payload.add_link_ids, [])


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

    return _save_campaign(db, campaign, payload.add_link_ids, payload.remove_link_ids)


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


def _campaign_report(
    db: Session,
    current_user: AuthenticatedUser,
    campaign_id: int | None,
    from_date: date | None,
    to_date: date | None,
    include_bots: bool,
    after_id: int,
    limit: int,
) -> CampaignAnalyticsOut:
    dates = report_range(from_date, to_date)
    with _report_transaction(db):
        return campaign_report(
            db, uuid.UUID(current_user.id), campaign_id, dates, include_bots, after_id, limit,
        )


@contextmanager
def _report_transaction(db: Session) -> Iterator[None]:
    try:
        db.execute(text("SET LOCAL statement_timeout = '5s'"))
        yield
    except SQLAlchemyError:
        db.rollback()
        logger.exception("Failed to load campaign analytics")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Could not load analytics. Please retry.",
        )


@campaigns_router.get("/report", response_model=CampaignAnalyticsOut)
def get_all_campaigns_report(
    db: Session = Depends(get_db),
    current_user: AuthenticatedUser = Depends(get_current_user),
    from_date: date | None = Query(default=None, alias="from"),
    to_date: date | None = Query(default=None, alias="to"),
    include_bots: bool = Query(default=False),
    after_id: int = Query(default=0, ge=0, le=2147483647),
    limit: int = Query(default=25, ge=1, le=100),
) -> CampaignAnalyticsOut:
    """Report links currently assigned to any of the caller's campaigns."""
    return _campaign_report(db, current_user, None, from_date, to_date, include_bots, after_id, limit)


@campaigns_router.get("/{campaign_id}/report", response_model=CampaignAnalyticsOut)
def get_campaign_report(
    campaign_id: int = Path(ge=1, le=2147483647),
    db: Session = Depends(get_db),
    current_user: AuthenticatedUser = Depends(get_current_user),
    from_date: date | None = Query(default=None, alias="from"),
    to_date: date | None = Query(default=None, alias="to"),
    include_bots: bool = Query(default=False),
    after_id: int = Query(default=0, ge=0, le=2147483647),
    limit: int = Query(default=25, ge=1, le=100),
) -> CampaignAnalyticsOut:
    """Report one owned campaign; totals are independent of member pagination."""
    return _campaign_report(db, current_user, campaign_id, from_date, to_date, include_bots, after_id, limit)



@campaigns_router.get("/report.csv", response_class=Response)
def download_all_campaigns_report(
    db: Session = Depends(get_db),
    current_user: AuthenticatedUser = Depends(get_current_user),
    from_date: date | None = Query(default=None, alias="from"),
    to_date: date | None = Query(default=None, alias="to"),
    include_bots: bool = Query(default=False),
) -> Response:
    return _download_campaign_report(db, current_user, None, from_date, to_date, include_bots)


@campaigns_router.get("/{campaign_id}/report.csv", response_class=Response)
def download_campaign_report(
    campaign_id: int = Path(ge=1, le=2147483647),
    db: Session = Depends(get_db),
    current_user: AuthenticatedUser = Depends(get_current_user),
    from_date: date | None = Query(default=None, alias="from"),
    to_date: date | None = Query(default=None, alias="to"),
    include_bots: bool = Query(default=False),
) -> Response:
    return _download_campaign_report(db, current_user, campaign_id, from_date, to_date, include_bots)


def _download_campaign_report(
    db: Session, current_user: AuthenticatedUser, campaign_id: int | None,
    from_date: date | None, to_date: date | None, include_bots: bool,
) -> Response:
    dates = report_range(from_date, to_date)
    with _report_transaction(db):
        report, daily = campaign_export(db, uuid.UUID(current_user.id), campaign_id, dates, include_bots)
    filename = f"campaign-{campaign_id}.csv" if campaign_id is not None else "campaigns.csv"
    return Response(
        campaign_csv(report, daily),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"', "Cache-Control": "no-store"},
    )
