import base64
import logging
import secrets
import string
import uuid
from datetime import date, datetime, timedelta, timezone
from urllib.parse import urlencode, urlsplit

from fastapi import HTTPException, status, APIRouter, Query, Request, Depends, Response
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy import func, or_, select, text, update
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.analytics_csv import report_csv
from app.analytics import all_links_report, link_report, overview_report, report_range
from app.auth.deps import get_current_user
from app.auth.tokens import AuthenticatedUser
from app.config import get_env
from app.database import get_db
from app.deeplink.classify import classify
from app.deeplink.detect import ClientContext, classify_client
from app.deeplink.respond import (
    ACTION_ANDROID_INTENT,
    ACTION_IOS_INTERSTITIAL,
    ACTION_NONE,
    ACTION_INTERSTITIAL_TAP,
    ACTION_WEB_FALLBACK,
    VALID_ACTIONS,
    build_intent_url,
    merge_query_params,
    render_interstitial,
    render_og_metadata,
)
from app.models import BioBlock, Campaign, ShortLink, ClickEvents, User
from app.ratelimit import BEACON_LIMITER
from app.visitor import client_key, country_from, referrer_host
from app.schemas import (
    DeepLinkBeacon,
    LinkOut,
    LinkPage,
    MeResponse,
    ShortLinkCreate,
    ShortLinkPatch,
    AnalyticsOut,
    AllLinksAnalyticsOut,
    OverviewAnalyticsOut,
)

logger = logging.getLogger(__name__)

#: Maximum number of generated codes tried before giving up on a collision.
MAX_CODE_GENERATION_ATTEMPTS = 5

#: Actions that describe what happened after the interstitial was shown.
#: They are funnel signals, so they never increase the click count.
FUNNEL_ACTIONS = (ACTION_INTERSTITIAL_TAP, ACTION_WEB_FALLBACK)

#: Query parameter a creator or a support flow can use to force the plain
#: web redirect and break a loop.
DEEP_LINK_DISABLE_PARAM = "no_dl"

#: The lifecycle states a link can be in (DATABASE_SCHEMA.md section 1).
LINK_STATUSES = frozenset({"active", "disabled", "deleted"})

#: Headline click counts cover the last 30 days of recorded taps.
CLICKS_30D_WINDOW = timedelta(days=30)

api_router = APIRouter(
    prefix="/api/v1/links",
    tags=["Links"]
)

analytics_router = APIRouter(
    prefix="/api/v1/analytics",
    tags=["Analytics"],
)

events_router = APIRouter(
    prefix="/api/v1/events",
    tags=["Events"]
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


def _require_campaign(db: Session, owner_id: str, campaign_id: int) -> int:
    """Confirm the campaign exists and belongs to this creator (FR-07).

    A valid id that belongs to someone else is never authorization
    (ARCHITECTURE 5), so it answers the same 404 as an unknown id.
    """
    owned = db.scalar(
        select(Campaign.id).where(
            Campaign.id == campaign_id,
            Campaign.owner_id == uuid.UUID(owner_id),
        )
    )

    if owned is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Campaign not found.",
        )

    return owned


def _owned_link_or_404(db: Session, link_id: int, owner_id: str) -> ShortLink:
    """Fetch one link of the signed in creator or raise the generic 404."""
    link = db.scalar(
        select(ShortLink).where(
            ShortLink.id == link_id,
            ShortLink.owner_id == uuid.UUID(owner_id),
        )
    )

    if not link:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No short url found please type correct url",
        )

    return link


def _editable_link_or_404(db: Session, link_id: int, owner_id: str) -> ShortLink:
    """Lock an owned, live link until the write transaction ends."""
    link = db.scalar(
        select(ShortLink)
        .where(
            ShortLink.id == link_id,
            ShortLink.owner_id == uuid.UUID(owner_id),
            ShortLink.status != "deleted",
        )
        # FOR NO KEY UPDATE serializes writers while allowing FK checks.
        .with_for_update(key_share=True)
    )

    if link is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No short url found please type correct url",
        )

    return link


def _total_clicks_30d(db: Session, link_ids: list[int]) -> dict[int, int]:
    """Recorded clicks per link for the last 30 days.

    Headline numbers exclude known bots and the interstitial funnel
    signals, which are not clicks (ANALYTICS_SPEC 2.1).
    """
    if not link_ids:
        return {}

    cutoff = datetime.now(timezone.utc) - CLICKS_30D_WINDOW

    rows = db.execute(
        select(ClickEvents.short_link_id, func.count())
        .where(ClickEvents.short_link_id.in_(link_ids))
        .where(ClickEvents.clicked_at >= cutoff)
        .where(ClickEvents.is_bot.is_(False))
        .where(ClickEvents.deep_link_action.notin_(FUNNEL_ACTIONS))
        .group_by(ClickEvents.short_link_id)
    ).all()

    return {link_id: count for link_id, count in rows}


def _insert_link(
    db: Session,
    original_url: str,
    short_code: str,
    owner_id: str,
) -> ShortLink | None:
    """Insert one link inside a savepoint.

    Returns the persisted link, or ``None`` when the unique constraint on
    the short code rejected it. The savepoint keeps the surrounding
    transaction usable, so the caller can retry with another code.
    """
    link = ShortLink(
        original_url=original_url,
        short_code=short_code,
        owner_id=uuid.UUID(owner_id),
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
    response_model=LinkOut,
    status_code=status.HTTP_201_CREATED,
)
def create_short_link(
    payload: ShortLinkCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: AuthenticatedUser = Depends(get_current_user),
):
    """Creates a new short link for the provided original URL."""

    if not current_user.email_verified:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Verify your email address before creating links.",
        )

    if payload.campaign_id is not None:
        _require_campaign(db, current_user.id, payload.campaign_id)

    original_url = str(payload.original_url)
    base_url = public_base_url(request)

    link: ShortLink | None = None

    if payload.alias:
        link = _insert_link(db, original_url, payload.alias, current_user.id)

        if link is None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="That alias is already taken.",
            )
    else:
        for _ in range(MAX_CODE_GENERATION_ATTEMPTS):
            candidate = generate_short_code()
            link = _insert_link(db, original_url, candidate, current_user.id)

            if link is not None:
                break

        if link is None:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Could not allocate a short code. Please retry.",
            )

    link.title = payload.title
    link.campaign_id = payload.campaign_id
    link.deep_link_enabled = payload.deep_link_enabled
    link.og_title = payload.og_title
    link.og_description = payload.og_description
    link.og_image = payload.og_image

    try:
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        logger.exception("Failed to persist short link")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Could not save the link. Please retry.",
        )

    return _link_out(link, base_url, _total_clicks_30d(db, [link.id]).get(link.id, 0))


@api_router.get("", response_model=LinkPage)
def list_links(
    request: Request,
    db: Session = Depends(get_db),
    current_user: AuthenticatedUser = Depends(get_current_user),
    limit: int = Query(default=25, ge=1, le=100),
    cursor: str | None = Query(default=None),
    link_status: str | None = Query(default=None, alias="status"),
    search: str | None = Query(default=None, alias="q", max_length=120),
    campaign_id: int | None = Query(default=None, ge=1),
):
    """List the links of the signed in creator.

    Soft-deleted links are hidden unless ``status=deleted`` asks for them,
    so the management surface never shows a link that is gone.
    """
    statement = select(ShortLink).where(
        ShortLink.owner_id == uuid.UUID(current_user.id)
    )

    if cursor:
        statement = statement.where(ShortLink.id > _decode_cursor(cursor))

    if campaign_id is not None:
        statement = statement.where(ShortLink.campaign_id == campaign_id)

    if link_status is None:
        statement = statement.where(ShortLink.status != "deleted")
    else:
        if link_status not in LINK_STATUSES:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="status must be one of: active, disabled, deleted.",
            )
        statement = statement.where(ShortLink.status == link_status)

    if search:
        pattern = f"%{search}%"
        statement = statement.where(
            or_(
                ShortLink.original_url.ilike(pattern),
                ShortLink.title.ilike(pattern),
                ShortLink.short_code.ilike(pattern),
            )
        )

    statement = statement.order_by(ShortLink.id).limit(limit + 1)

    rows = list(db.scalars(statement).all())

    has_more = len(rows) > limit
    rows = rows[:limit]

    base_url = public_base_url(request)
    totals = _total_clicks_30d(db, [link.id for link in rows])

    return LinkPage(
        items=[
            _link_out(link, base_url, totals.get(link.id, 0)) for link in rows
        ],
        next_cursor=_encode_cursor(rows[-1].id) if has_more and rows else None,
    )


@api_router.get("/me", response_model=MeResponse)
def get_me(
    db: Session = Depends(get_db),
    current_user: AuthenticatedUser = Depends(get_current_user),
):
    """Return the account behind the request."""
    user = db.scalar(
        select(User).where(User.id == uuid.UUID(current_user.id))
    )

    return MeResponse(
        id=current_user.id,
        email=current_user.email,
        display_name=current_user.display_name,
        plan=user.plan if user else "free",
        email_verified=current_user.email_verified,
    )


@api_router.get("/{link_id}", response_model=LinkOut)
def get_link(
    link_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: AuthenticatedUser = Depends(get_current_user),
):
    """Return one link of the signed in creator."""
    link = _owned_link_or_404(db, link_id, current_user.id)

    return _link_out(
        link,
        public_base_url(request),
        _total_clicks_30d(db, [link.id]).get(link.id, 0),
    )


def _link_out(link: ShortLink, base_url: str, total_clicks_30d: int) -> LinkOut:
    return LinkOut(
        id=link.id,
        short_code=link.short_code,
        short_url=f"{base_url}/{link.short_code}",
        original_url=link.original_url,
        title=link.title,
        campaign_id=link.campaign_id,
        status=link.status,
        deep_link_enabled=link.deep_link_enabled,
        og_title=link.og_title,
        og_description=link.og_description,
        og_image=link.og_image,
        created_at=link.created_at,
        updated_at=link.updated_at,
        total_clicks_30d=total_clicks_30d,
    )


def _encode_cursor(link_id: int) -> str:
    return base64.urlsafe_b64encode(str(link_id).encode()).decode().rstrip("=")


def _decode_cursor(cursor: str) -> int:
    padding = "=" * (-len(cursor) % 4)

    try:
        return int(base64.urlsafe_b64decode(cursor + padding).decode())
    except (ValueError, UnicodeDecodeError) as error:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The cursor is not valid.",
        ) from error


@api_router.patch("/{link_id}", response_model=LinkOut)
def update_short_link(
    link_id: int,
    payload: ShortLinkPatch,
    request: Request,
    db: Session = Depends(get_db),
    current_user: AuthenticatedUser = Depends(get_current_user),
):
    """Edit one link (FR-05).

    Omitted fields keep their stored value; a nullable field sent as
    ``null`` clears it. Every destination is re-checked against the
    smart-link policy (FR-12), and a campaign must belong to the caller.
    """
    link = _editable_link_or_404(db, link_id, current_user.id)
    provided = payload.model_fields_set

    # Resolve the campaign first: an invalid update must leave every
    # stored field untouched (FR-05).
    new_campaign_id: int | None = None
    if "campaign_id" in provided and payload.campaign_id is not None:
        new_campaign_id = _require_campaign(db, current_user.id, payload.campaign_id)

    if "original_url" in provided:
        if payload.original_url is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="original_url cannot be cleared.",
            )
        link.original_url = str(payload.original_url)

    if "title" in provided:
        link.title = payload.title

    if "campaign_id" in provided:
        link.campaign_id = new_campaign_id

    if "deep_link_enabled" in provided:
        if payload.deep_link_enabled is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="deep_link_enabled cannot be cleared.",
            )
        link.deep_link_enabled = payload.deep_link_enabled

    if "og_title" in provided:
        link.og_title = payload.og_title

    if "og_description" in provided:
        link.og_description = payload.og_description

    if "og_image" in provided:
        link.og_image = payload.og_image

    try:
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        logger.exception("Failed to update short link %s", link_id)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Could not save the link. Please retry.",
        )

    return _link_out(
        link,
        public_base_url(request),
        _total_clicks_30d(db, [link.id]).get(link.id, 0),
    )


def _set_link_status(
    link_id: int,
    new_status: str,
    request: Request,
    db: Session,
    current_user: AuthenticatedUser,
) -> LinkOut:
    """Move one link between the active and disabled states (FR-05)."""
    try:
        link = _editable_link_or_404(db, link_id, current_user.id)
        link.status = new_status
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        logger.exception("Failed to change status of short link %s", link_id)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Could not save the link. Please retry.",
        )

    return _link_out(
        link,
        public_base_url(request),
        _total_clicks_30d(db, [link.id]).get(link.id, 0),
    )


@api_router.post("/{link_id}/deactivate", response_model=LinkOut)
def deactivate_short_link(
    link_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: AuthenticatedUser = Depends(get_current_user),
):
    """Disable a link: the public redirect answers the generic 404."""
    return _set_link_status(link_id, "disabled", request, db, current_user)


@api_router.post("/{link_id}/activate", response_model=LinkOut)
def activate_short_link(
    link_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: AuthenticatedUser = Depends(get_current_user),
):
    """Bring a disabled link back into service."""
    return _set_link_status(link_id, "active", request, db, current_user)


@api_router.delete("/{link_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_short_link(
    link_id: int,
    db: Session = Depends(get_db),
    current_user: AuthenticatedUser = Depends(get_current_user),
):
    """Soft delete a link (FR-05).

    The link disappears immediately and its code stops serving; a later
    purge job hard-deletes it (DATABASE_SCHEMA.md, invariant 3). Bio
    blocks that referenced it are nulled in the same transaction, so a
    public page never renders a dead button.
    """
    try:
        link = _editable_link_or_404(db, link_id, current_user.id)
        link.status = "deleted"
        link.deleted_at = datetime.now(timezone.utc)

        db.execute(
            update(BioBlock)
            .where(BioBlock.short_link_id == link.id)
            .values(short_link_id=None)
        )
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        logger.exception("Failed to delete short link %s", link_id)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Could not delete the link. Please retry.",
        )

    return Response(status_code=status.HTTP_204_NO_CONTENT)


@api_router.get("/{link_id}/analytics", response_model=AnalyticsOut)
def get_link_analytic(
    link_id: int,
    db: Session = Depends(get_db),
    current_user: AuthenticatedUser = Depends(get_current_user),
    from_date: date | None = Query(default=None, alias="from"),
    to_date: date | None = Query(default=None, alias="to"),
    include_bots: bool = Query(default=False),
) -> AnalyticsOut:
    """Return bounded, owner-only recorded-request analytics (FR-09)."""
    dates = report_range(from_date, to_date)
    try:
        db.execute(text("SET LOCAL statement_timeout = '5s'"))
        link = _owned_link_or_404(db, link_id, current_user.id)
        return link_report(db, link, dates, include_bots)
    except SQLAlchemyError:
        db.rollback()
        logger.exception("Failed to load link analytics")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Could not load analytics. Please retry.",
        )


@analytics_router.get("/links", response_model=AllLinksAnalyticsOut)
def get_all_links_analytics(
    db: Session = Depends(get_db),
    current_user: AuthenticatedUser = Depends(get_current_user),
    from_date: date | None = Query(default=None, alias="from"),
    to_date: date | None = Query(default=None, alias="to"),
    include_bots: bool = Query(default=False),
) -> AllLinksAnalyticsOut:
    """Aggregate the caller's current smart links using the per-link filters."""
    dates = report_range(from_date, to_date)
    try:
        db.execute(text("SET LOCAL statement_timeout = '5s'"))
        return all_links_report(db, uuid.UUID(current_user.id), dates, include_bots)
    except SQLAlchemyError:
        db.rollback()
        logger.exception("Failed to load all-links analytics")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Could not load analytics. Please retry.",
        )


@api_router.get("/{link_id}/analytics.csv", response_class=Response)
def download_link_analytics(
    link_id: int,
    db: Session = Depends(get_db),
    current_user: AuthenticatedUser = Depends(get_current_user),
    from_date: date | None = Query(default=None, alias="from"),
    to_date: date | None = Query(default=None, alias="to"),
    include_bots: bool = Query(default=False),
) -> Response:
    report = get_link_analytic(link_id, db, current_user, from_date, to_date, include_bots)
    return report_csv(report, f"link-{link_id}.csv")


@analytics_router.get("/links.csv", response_class=Response)
def download_all_links_analytics(
    db: Session = Depends(get_db),
    current_user: AuthenticatedUser = Depends(get_current_user),
    from_date: date | None = Query(default=None, alias="from"),
    to_date: date | None = Query(default=None, alias="to"),
    include_bots: bool = Query(default=False),
) -> Response:
    report = get_all_links_analytics(db, current_user, from_date, to_date, include_bots)
    return report_csv(report, "links.csv")


@analytics_router.get("/overview", response_model=OverviewAnalyticsOut)
def get_analytics_overview(
    db: Session = Depends(get_db),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> OverviewAnalyticsOut:
    """Current inventory and recorded activity for the creator home."""
    try:
        db.execute(text("SET LOCAL statement_timeout = '5s'"))
        return overview_report(db, uuid.UUID(current_user.id))
    except SQLAlchemyError:
        db.rollback()
        logger.exception("Failed to load analytics overview")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Could not load analytics. Please retry.",
        )


@events_router.post("/beacon", status_code=status.HTTP_204_NO_CONTENT)
def record_deep_link_beacon(
    payload: DeepLinkBeacon,
    request: Request,
    db: Session = Depends(get_db)
):
    """Record what happened after the interstitial page was shown.

    The beacon is a funnel signal, not a click, so it never increases the
    click count a creator sees.
    """
    if not BEACON_LIMITER.allow(client_key(request)):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many requests. Please slow down.",
            headers={"Retry-After": "60"},
        )

    if payload.action not in VALID_ACTIONS:
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    link = db.scalar(
        select(ShortLink).where(
            ShortLink.short_code == payload.code,
            # A funnel beacon only exists for a link that could have shown
            # the interstitial, so an inactive link never records one.
            ShortLink.status == "active",
        )
    )

    if not link:
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    client = classify_client(request.headers.get("user-agent"))

    event = ClickEvents(
        short_link_id=link.id,
        device_type=client.device_type,
        os=client.os,
        browser=client.browser,
        source_app=client.source_app,
        is_bot=client.is_bot,
        deep_link_action=payload.action,
        campaign_id=link.campaign_id,
    )

    try:
        db.add(event)
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        logger.warning("Deep link beacon lost for short code %s", payload.code)

    return Response(status_code=status.HTTP_204_NO_CONTENT)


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
    """Resolve a short code and send the visitor to the destination.

    The visitor is routed to the destination app when the tap happened
    inside another app's web view, which is the case where a plain
    redirect leaves the follower logged out and stranded.
    """
    statement = select(
        ShortLink
        ).where(
            ShortLink.short_code == short_code,
            # Disabled and deleted links answer the same generic 404 as a
            # code that never existed, so the public path never discloses
            # what happened to a link.
            ShortLink.status == "active",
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

    client = classify_client(request.headers.get("user-agent"))

    extra_query = _tracking_query(request)
    destination = merge_query_params(link.original_url, extra_query)

    # A crawler or link preview fetcher receives metadata, never a redirect,
    # so a shared link still unfurls correctly in a chat window.
    if client.is_bot:
        _record_click(db, link, request, client, ACTION_NONE)

        return HTMLResponse(
            render_og_metadata(
                title=link.og_title or _default_title(link),
                description=link.og_description or _default_description(link),
                image=link.og_image or f"{public_base_url(request)}/og-default.png",
                url=f"{public_base_url(request)}/{link.short_code}",
            ),
            status_code=status.HTTP_200_OK,
            headers={"Cache-Control": "public, max-age=600"},
        )

    match = None

    if link.deep_link_enabled and not _deep_link_disabled(request):
        match = classify(destination)

    # Android: an intent URL escapes the web view of the source app.
    if match and client.os == "android" and client.is_in_app_webview:
        if match.android_package:
            _record_click(db, link, request, client, ACTION_ANDROID_INTENT)

            return RedirectResponse(
                url=build_intent_url(destination, match.android_package),
                status_code=status.HTTP_302_FOUND,
            )

    # iOS: a web view cannot be left silently, so the interstitial asks and
    # offers a manual button next to the automatic attempt.
    if match and client.os == "ios" and client.is_in_app_webview:
        if match.ios_scheme:
            _record_click(db, link, request, client, ACTION_IOS_INTERSTITIAL)

            return HTMLResponse(
                render_interstitial(
                    display_name=match.display_name,
                    scheme=match.ios_scheme,
                    web_url=destination,
                ),
                status_code=status.HTTP_200_OK,
                headers={
                    "Cache-Control": "no-store",
                    "Content-Security-Policy": (
                        "default-src 'none'; style-src 'unsafe-inline'; "
                        "script-src 'unsafe-inline'; base-uri 'none'; "
                        "form-action 'none'"
                    ),
                },
            )

    # Everywhere else the destination URL is enough: a normal browser
    # already opens the app through the platform's universal or app links.
    _record_click(db, link, request, client, ACTION_NONE)

    return RedirectResponse(
        url=destination,
        status_code=status.HTTP_302_FOUND
    )


def _deep_link_disabled(request: Request) -> bool:
    """Return True when the request asks for the plain web redirect."""
    return request.query_params.get(DEEP_LINK_DISABLE_PARAM) == "1"


def _tracking_query(request: Request) -> str:
    """Return the tracking parameters of the short URL.

    The deep link opt out parameter is not forwarded to the destination.
    """
    pairs = [
        (key, value)
        for key, value in request.query_params.multi_items()
        if key != DEEP_LINK_DISABLE_PARAM
    ]

    if not pairs:
        return ""

    return urlencode(pairs)


def _default_title(link: ShortLink) -> str:
    host = urlsplit(link.original_url).hostname or link.original_url

    return f"Open {host}"


def _default_description(link: ShortLink) -> str:
    return "This link was shared through LinkPulse."


def _record_click(
    db: Session,
    link: ShortLink,
    request: Request,
    client: ClientContext,
    action: str,
) -> None:
    """Store one click event.

    A failed write is logged and dropped: an already resolved redirect must
    still be served (PRD FR-08).
    """
    if request.method == "HEAD":
        return

    event = ClickEvents(
        short_link_id=link.id,
        referrer_host=referrer_host(request.headers.get("referer")),
        device_type=client.device_type,
        os=client.os,
        browser=client.browser,
        source_app=client.source_app,
        country=country_from(request),
        is_bot=client.is_bot,
        deep_link_action=action,
        campaign_id=link.campaign_id,
    )

    try:
        db.add(event)
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        logger.warning("Click event lost for short code %s", link.short_code)
