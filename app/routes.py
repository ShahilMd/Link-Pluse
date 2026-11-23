import logging
import secrets
import string
from urllib.parse import urlencode, urlsplit

from fastapi import HTTPException, status, APIRouter, Request, Depends, Response
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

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
from app.models import ShortLink, ClickEvents
from app.ratelimit import BEACON_LIMITER
from app.schemas import (
    DeepLinkBeacon,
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
