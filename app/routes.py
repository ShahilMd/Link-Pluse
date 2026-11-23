import base64
import logging
import secrets
import string
import uuid
from urllib.parse import urlencode, urlsplit

from fastapi import HTTPException, status, APIRouter, Query, Request, Depends, Response
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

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
from app.models import ShortLink, ClickEvents, User
from app.ratelimit import BEACON_LIMITER
from app.schemas import (
    DeepLinkBeacon,
    LinkOut,
    LinkPage,
    MeResponse,
    ShortLinkCreate,
    ShortLinkResponse,
    LinkAnalyticResponse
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

api_router = APIRouter(
    prefix="/api/v1/links",
    tags=["Links"]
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
    response_model=ShortLinkResponse,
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

    link.deep_link_enabled = payload.deep_link_enabled
    link.og_title = payload.og_title
    link.og_description = payload.og_description
    link.og_image = payload.og_image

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
        deep_link_enabled=payload.deep_link_enabled,
        og_title=payload.og_title,
        og_description=payload.og_description,
        og_image=payload.og_image,
    )


@api_router.get("", response_model=LinkPage)
def list_links(
    request: Request,
    db: Session = Depends(get_db),
    current_user: AuthenticatedUser = Depends(get_current_user),
    limit: int = Query(default=25, ge=1, le=100),
    cursor: str | None = Query(default=None),
    link_status: str | None = Query(default=None, alias="status"),
    search: str | None = Query(default=None, max_length=120),
):
    """List the links of the signed in creator."""
    statement = select(ShortLink).where(
        ShortLink.owner_id == uuid.UUID(current_user.id)
    )

    if cursor:
        statement = statement.where(ShortLink.id > _decode_cursor(cursor))

    if search:
        statement = statement.where(ShortLink.original_url.ilike(f"%{search}%"))

    statement = statement.order_by(ShortLink.id).limit(limit + 1)

    rows = list(db.scalars(statement).all())

    has_more = len(rows) > limit
    rows = rows[:limit]

    base_url = public_base_url(request)

    return LinkPage(
        items=[_link_out(link, base_url) for link in rows],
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
    link = db.scalar(
        select(ShortLink).where(
            ShortLink.id == link_id,
            ShortLink.owner_id == uuid.UUID(current_user.id),
        )
    )

    if not link:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No short url found please type correct url",
        )

    return _link_out(link, public_base_url(request))


def _link_out(link: ShortLink, base_url: str) -> LinkOut:
    return LinkOut(
        id=link.id,
        short_code=link.short_code,
        short_url=f"{base_url}/{link.short_code}",
        original_url=link.original_url,
        deep_link_enabled=link.deep_link_enabled,
        og_title=link.og_title,
        og_description=link.og_description,
        og_image=link.og_image,
        created_at=link.created_at,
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


@api_router.get(
    "/{link_id}/analytics",
    response_model= LinkAnalyticResponse
)
def get_link_analytic(
    link_id:int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: AuthenticatedUser = Depends(get_current_user),
):
    link = db.scalar(
        select(ShortLink).where(
            ShortLink.id == link_id,
            ShortLink.owner_id == uuid.UUID(current_user.id),
        )
    )

    if not link:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No short url found please type correct url"
        )

    statement = (
        select(func.count())
        .select_from(ClickEvents)
        .where(ClickEvents.short_link_id == link_id)
        .where(ClickEvents.deep_link_action.notin_(FUNNEL_ACTIONS))
    )


    total_clicks = db.scalar(statement) or 0


    return LinkAnalyticResponse(
        short_code=link.short_code,
        original_url=link.original_url,
        total_clicks=total_clicks,
        created_at=link.created_at,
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
    if not BEACON_LIMITER.allow(_client_key(request)):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many requests. Please slow down.",
            headers={"Retry-After": "60"},
        )

    if payload.action not in VALID_ACTIONS:
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    link = db.scalar(
        select(ShortLink).where(ShortLink.short_code == payload.code)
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
        referrer_host=_referrer_host(request.headers.get("referer")),
        device_type=client.device_type,
        os=client.os,
        browser=client.browser,
        source_app=client.source_app,
        country=_country(request),
        is_bot=client.is_bot,
        deep_link_action=action,
    )

    try:
        db.add(event)
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        logger.warning("Click event lost for short code %s", link.short_code)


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


def _country(request: Request) -> str | None:
    """Read the coarse country from the edge headers.

    The IP address itself is never read or stored (PRD NFR-01).
    """
    for header in ("cf-ipcountry", "x-vercel-ip-country", "x-country-code"):
        value = request.headers.get(header)

        if value and len(value) == 2 and value.isalpha():
            return value.upper()

    return None


def _client_key(request: Request) -> str:
    """Return the key a rate limit is counted against."""
    client_host = request.headers.get("x-forwarded-for")

    if client_host:
        return client_host.split(",")[0].strip()

    return request.client.host if request.client else "unknown"
