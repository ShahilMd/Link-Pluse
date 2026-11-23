import logging
import secrets
import string
from urllib.parse import urlsplit

from fastapi import HTTPException, status, APIRouter, Request, Depends
from fastapi.responses import RedirectResponse
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.config import get_env
from app.database import get_db
from app.models import ShortLink, ClickEvents
from app.schemas import (
    ShortLinkCreate,
    ShortLinkResponse,
    LinkAnalyticResponse
)

logger = logging.getLogger(__name__)

#: Maximum number of generated codes tried before giving up on a collision.
MAX_CODE_GENERATION_ATTEMPTS = 5

api_router = APIRouter(
    prefix="/api/v1/links",
    tags=["Links"]
)

redirect_router = APIRouter(
    tags=["Redirects"]
)


def generate_short_code(length: int = 7) -> str:


    if not isinstance(length, int) or isinstance(length, bool):
        raise TypeError("length must be a string")

    if length <= 0:
        raise ValueError("length should be grater then 0")

    characters = string.ascii_letters + string.digits

    return ''.join(secrets.choice(characters) for _ in range(length))


def public_base_url(request: Request) -> str:
    """Return the trusted origin used to build short URLs.

    A configured ``PUBLIC_BASE_URL`` always wins so that a forged ``Host``
    header can never make the API hand out links pointing somewhere else.
    """
    configured = get_env.PUBLIC_BASE_URL

    if configured:
        return configured.rstrip("/")

    return str(request.base_url).rstrip("/")


def _insert_link(db: Session, original_url: str, short_code: str) -> ShortLink | None:
    """Insert one link inside a savepoint.

    Returns the persisted link, or ``None`` when the unique constraint on
    the short code rejected it. The savepoint keeps the surrounding
    transaction usable, so the caller can retry with another code.
    """
    link = ShortLink(
        original_url=original_url,
        short_code=short_code,
    )

    try:
        with db.begin_nested():
            db.add(link)
            db.flush()
    except IntegrityError:
        return None

    return link


@api_router.post(
    "",
    response_model=ShortLinkResponse,
    status_code=status.HTTP_201_CREATED
)
def create_short_link(
    payload: ShortLinkCreate,
    request: Request,
    db: Session = Depends(get_db)
):
    """Creates a new short link for the provided original URL."""

    original_url = str(payload.original_url)
    base_url = public_base_url(request)

    link: ShortLink | None = None

    if payload.alias:
        link = _insert_link(db, original_url, payload.alias)

        if link is None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="That alias is already taken.",
            )
    else:
        for _ in range(MAX_CODE_GENERATION_ATTEMPTS):
            candidate = generate_short_code()
            link = _insert_link(db, original_url, candidate)

            if link is not None:
                break

        if link is None:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Could not allocate a short code. Please retry.",
            )

    short_code = link.short_code
    link_id = link.id

    try:
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        logger.exception("Failed to persist short link")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Could not save the link. Please retry.",
        )

    return ShortLinkResponse(
        id=link_id,
        original_url=original_url,
        short_code=short_code,
        short_url=f"{base_url}/{short_code}",
    )


@api_router.get(
    "/{link_id}/analytics",
    response_model= LinkAnalyticResponse
)
def get_link_analytic(
    link_id:int,
    request: Request,
    db: Session = Depends(get_db)
):
    link = db.get(ShortLink, link_id)

    if not link:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No short url found please type correct url"
        )

    statement = (
        select(func.count())
        .select_from(ClickEvents)
        .where(ClickEvents.short_link_id == link_id)
    )


    total_clicks = db.scalar(statement) or 0


    return LinkAnalyticResponse(
        short_code=link.short_code,
        original_url=link.original_url,
        total_clicks=total_clicks,
        created_at=link.created_at,
    )



@redirect_router.api_route(
    "/{short_code}",
    methods=["GET", "HEAD"],
    tags=["Redirects"],
)
def redirect_to_original_url(
    short_code: str,
    request: Request,
    db: Session = Depends(get_db)
):
    """Redirects to the original URL based on the provided short code."""
    statement = select(
        ShortLink
        ).where(
            ShortLink.short_code == short_code
        )

    try:
        link = db.scalar(statement)
    except SQLAlchemyError:
        db.rollback()
        logger.exception("Failed to resolve short code")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="This link is temporarily unavailable.",
        )

    if not link:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Short link not found"
        )

    destination = link.original_url

    # HEAD requests describe the redirect without following it, so they are
    # never counted as a click.
    if request.method != "HEAD":
        click_event = ClickEvents(
            short_link_id=link.id,
            referrer_host=_referrer_host(request.headers.get("referer")),
        )

        try:
            db.add(click_event)
            db.commit()
        except SQLAlchemyError:
            # Analytics must never block a redirect that was already resolved.
            db.rollback()
            logger.warning("Click event lost for short code %s", short_code)

    return RedirectResponse(
        url=destination,
        status_code=status.HTTP_302_FOUND
    )


def _referrer_host(referer: str | None) -> str | None:
    """Reduce a referrer header to its hostname only.

    Paths, query strings and credentials are dropped before storage
    (PRD NFR-01). Invalid referrers are recorded as unknown.
    """
    if not referer:
        return None

    try:
        host = urlsplit(referer).hostname
    except ValueError:
        return None

    return host.lower() if host else None
