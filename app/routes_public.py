"""The public, unauthenticated surface of a bio page.

Two kinds of route live here:

* a readable page, addressed by username and only ever returned when it is
  published, so a draft is invisible to the internet;
* two fire-and-forget beacons that record what a visitor did.

The beacons answer ``204`` no matter what happened, even for an unknown
page or block, because the alternative would let anyone probe which pages
and blocks exist (BIO_PAGES.md section 4). Rate limiting is the only
condition that answers anything else.
"""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException, Path, Request, Response, status
from pydantic import BaseModel, EmailStr
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.database import get_db
from app.deeplink.detect import classify_client
from app.models import BioBlock, BioFormSubmission, BioProfile, BioPageEvent, ShortLink, User
from app.ratelimit import BIO_EVENT_LIMITER, SlidingWindowLimiter
from app.routes import public_base_url
from app.schemas_bio import (
    PublicBioBlock,
    PublicBioOut,
    PublicBioTheme,
    PublicBlockClick,
)
from app.themes import PAID_PLANS, BioTheme, resolve_theme
from app.visitor import client_key, country_from, referrer_host

logger = logging.getLogger(__name__)
FORM_LIMITER = SlidingWindowLimiter(limit=10, window_seconds=60)

public_bio_router = APIRouter(
    prefix="/api/v1/public/bio",
    tags=["Public bio"],
)

PAGE_NOT_FOUND_MESSAGE = "That page does not exist."

#: The renderer is cached briefly at the edge; a beacon is what counts a
#: view, so a cached copy costs nothing in analytics truth.
CACHE_CONTROL = "public, max-age=0, s-maxage=60, stale-while-revalidate=300"

RATE_LIMITED_MESSAGE = "Too many requests. Please slow down."


def _published_profile(db: Session, username: str) -> BioProfile | None:
    """Return the page only when the creator published it."""
    handle = username.lstrip("@").strip()

    if not handle:
        return None

    return db.scalar(
        select(BioProfile).where(
            BioProfile.username == handle,
            BioProfile.status == "published",
        )
    )


def _public_blocks(
    db: Session,
    profile: BioProfile,
    base_url: str,
) -> list[PublicBioBlock]:
    """Resolve visible blocks into what the renderer needs."""
    blocks = list(
        db.scalars(
            select(BioBlock)
            .where(
                BioBlock.profile_id == profile.id,
                BioBlock.is_visible.is_(True),
            )
            .order_by(BioBlock.sort_order, BioBlock.id)
        )
    )

    referenced = {
        block.short_link_id
        for block in blocks
        if block.type == "smart_link_ref" and block.short_link_id is not None
    }

    links: dict[int, ShortLink] = {}

    if referenced:
        links = {
            link.id: link
            for link in db.scalars(
                select(ShortLink).where(
                    ShortLink.id.in_(referenced),
                    ShortLink.owner_id == profile.owner_id,
                    ShortLink.status == "active",
                )
            )
        }

    rendered: list[PublicBioBlock] = []

    for block in blocks:
        href = block.url
        title = block.title

        if block.type == "smart_link_ref":
            link = links.get(block.short_link_id) if block.short_link_id else None

            # Only active links can serve a public redirect.
            if link is None:
                continue

            href = f"{base_url}/{link.short_code}"
            title = title or link.og_title or link.short_code

        rendered.append(
            PublicBioBlock(
                id=block.id,
                type=block.type,
                title=title,
                href=href,
                payload=block.payload or {},
            )
        )

    return rendered


def _theme_out(theme: BioTheme) -> PublicBioTheme:
    resolved = resolve_theme(theme)

    return PublicBioTheme(
        preset=resolved.preset,
        background={
            "type": resolved.background_type,
            "from": resolved.background_from,
            "to": resolved.background_to,
            "pattern": resolved.pattern,
        },
        text=resolved.text,
        accent=resolved.accent,
        button={
            "style": resolved.button_style,
            "radius": resolved.button_radius,
        },
        font=resolved.font,
        css_variables=resolved.css_variables(),
    )


@public_bio_router.get("/{username}", response_model=PublicBioOut)
def read_public_page(
    request: Request,
    response: Response,
    username: str = Path(min_length=1, max_length=40),
    db: Session = Depends(get_db),
):
    """Return a published page and its visible blocks.

    Unknown and unpublished pages answer the same 404, so the public cannot
    tell a reserved name from a draft.
    """
    profile = _published_profile(db, username)

    if profile is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=PAGE_NOT_FOUND_MESSAGE,
        )

    response.headers["Cache-Control"] = CACHE_CONTROL

    plan = db.scalar(select(User.plan).where(User.id == profile.owner_id)) or "free"

    theme = BioTheme.model_validate(profile.theme)

    return PublicBioOut(
        username=profile.username,
        display_name=profile.display_name,
        bio=profile.bio,
        avatar_url=profile.avatar_url,
        header=profile.header,
        social_icons=profile.social_icons or [],
        seo_title=profile.seo_title,
        seo_description=profile.seo_description,
        theme=_theme_out(theme),
        blocks=_public_blocks(
            db,
            profile,
            public_base_url(request),
        ),
        show_badge=plan not in PAID_PLANS or theme.overrides.show_badge is True,
    )


def _require_allowance(request: Request) -> None:
    if not BIO_EVENT_LIMITER.allow(client_key(request)):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=RATE_LIMITED_MESSAGE,
            headers={"Retry-After": "60"},
        )


def _record_event(
    db: Session,
    profile: BioProfile,
    request: Request,
    event_type: str,
    block_id: int | None = None,
) -> None:
    """Store one parsed event. A lost write is never an error for the visitor."""
    client = classify_client(request.headers.get("user-agent"))

    event = BioPageEvent(
        bio_profile_id=profile.id,
        block_id=block_id,
        event_type=event_type,
        referrer_host=referrer_host(request.headers.get("referer")),
        device_type=client.device_type,
        os=client.os,
        source_app=client.source_app,
        country=country_from(request),
        is_bot=client.is_bot,
    )

    try:
        db.add(event)
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        logger.warning(
            "Bio %s event lost for page %s",
            event_type,
            profile.username,
        )


@public_bio_router.post("/{username}/page-view", status_code=status.HTTP_204_NO_CONTENT)
def record_page_view(
    request: Request,
    username: str = Path(min_length=1, max_length=40),
    db: Session = Depends(get_db),
):
    """Record one view of a published page.

    The renderer sends this after the page is on screen, so a load that
    never painted is not counted and a crawler that does not run scripts
    produces no view at all. Bots that do run scripts are still flagged.
    """
    _require_allowance(request)

    profile = _published_profile(db, username)

    if profile is not None:
        _record_event(db, profile, request, "page_view")

    return Response(status_code=status.HTTP_204_NO_CONTENT)


@public_bio_router.post("/{username}/block-click", status_code=status.HTTP_204_NO_CONTENT)
def record_block_click(
    payload: PublicBlockClick,
    request: Request,
    username: str = Path(min_length=1, max_length=40),
    db: Session = Depends(get_db),
):
    """Record one tap on a visible block of a published page."""
    _require_allowance(request)

    profile = _published_profile(db, username)

    if profile is None:
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    block = db.scalar(
        select(BioBlock).where(
            BioBlock.id == payload.block_id,
            BioBlock.profile_id == profile.id,
            BioBlock.is_visible.is_(True),
        )
    )

    if block is not None:
        _record_event(db, profile, request, "block_click", block.id)

    return Response(status_code=status.HTTP_204_NO_CONTENT)


class FormSubmissionIn(BaseModel):
    email: EmailStr


@public_bio_router.post("/{username}/forms/{block_id}/submissions", status_code=204)
def submit_form(
    request: Request,
    body: FormSubmissionIn,
    block_id: int = Path(ge=1, le=2147483647),
    username: str = Path(min_length=1, max_length=40),
    db: Session = Depends(get_db),
) -> Response:
    if not FORM_LIMITER.allow(client_key(request)):
        raise HTTPException(429, "Please try again in a minute.")
    try:
        block = db.scalar(
            select(BioBlock.id)
            .join(BioProfile, BioBlock.profile_id == BioProfile.id)
            .where(
                BioProfile.username == username,
                BioProfile.status == "published",
                BioBlock.id == block_id,
                BioBlock.type == "form",
                BioBlock.is_visible.is_(True),
            )
            .with_for_update(of=BioBlock)
        )
        if block is not None:
            count = db.scalar(
                select(func.count()).select_from(BioFormSubmission)
                .where(BioFormSubmission.block_id == block)
            )
            if count >= 1000:
                raise HTTPException(409, "This form has reached its submission limit.")
            db.execute(
                insert(BioFormSubmission)
                .values(block_id=block, email=body.email.lower())
                .on_conflict_do_nothing(constraint="uq_bio_form_email")
            )
            db.commit()
    except SQLAlchemyError:
        db.rollback()
        logger.exception("Could not store bio form submission")
        raise HTTPException(503, "Could not submit the form. Please retry.")
    return Response(status_code=204)
