"""Client classification for the deep linking engine.

Pure functions, no I/O and no storage. The raw user agent is inspected in
memory and only the resulting facts are ever persisted (PRD NFR-01).
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ClientContext:
    """What the engine needs to know about the visitor's device."""

    os: str
    is_mobile: bool
    is_in_app_webview: bool
    source_app: str | None
    is_bot: bool
    device_type: str
    browser: str


#: Crawlers and link preview fetchers. These receive metadata instead of a
#: redirect, so a shared link still unfurls correctly in a chat window.
BOT_SIGNATURES: tuple[str, ...] = (
    "whatsapp",
    "facebookexternalhit",
    "facebot",
    "facebookcatalog",
    "twitterbot",
    "slackbot",
    "slack-imgproxy",
    "discordbot",
    "telegrambot",
    "linkedinbot",
    "applebot",
    "embedly",
    "redditbot",
    "pinterestbot",
    "googlebot",
    "google-inspectiontool",
    "bingbot",
    "duckduckbot",
    "baiduspider",
    "yandexbot",
    "ahrefsbot",
    "semrushbot",
    "curl/",
    "wget/",
    "python-requests",
    "postmanruntime",
    "okhttp",
    "axios",
    "headlesschrome",
)

#: In-app browsers, keyed by the app that owns them. The value is the name
#: stored in analytics as the source app.
SOURCE_APP_SIGNATURES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("instagram", ("instagram",)),
    ("facebook", ("fban", "fbav", "fb_iab", "fbios", "messenger")),
    ("tiktok", ("musical_ly", "bytedancewebview", "tiktok")),
    ("x", ("twitter",)),
    ("snapchat", ("snapchat",)),
    ("linkedin", ("linkedinapp",)),
    ("pinterest", ("pinterest",)),
    ("reddit", ("reddit",)),
)

#: Android marks its embedded WebView with a "wv" build token.
_ANDROID_WEBVIEW_TOKEN = "; wv"

#: iOS application WebViews expose the AppleWebKit token without Safari.
_IOS_WEBKIT_TOKEN = "applewebkit"
_IOS_SAFARI_TOKENS = ("safari", "crios", "fxios", "edgios")

#: Browser families, checked in order. Chrome must be checked before Safari
#: because the Chrome user agent also contains the Safari token.
BROWSER_SIGNATURES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("edge", ("edg/", "edga/", "edgios/")),
    ("opera", ("opr/", "opera")),
    ("samsung", ("samsungbrowser",)),
    ("firefox", ("firefox", "fxios")),
    ("chrome", ("chrome/", "crios")),
    ("safari", ("safari",)),
)


def is_bot(user_agent: str | None) -> bool:
    """Return True when the user agent belongs to a crawler or preview bot."""
    if not user_agent:
        return True

    lowered = user_agent.lower()

    return any(signature in lowered for signature in BOT_SIGNATURES)


def detect_source_app(user_agent: str | None) -> str | None:
    """Return the app that owns the web view, if any."""
    if not user_agent:
        return None

    lowered = user_agent.lower()

    for app, signatures in SOURCE_APP_SIGNATURES:
        if any(signature in lowered for signature in signatures):
            return app

    return None


def detect_os(user_agent: str | None) -> str:
    """Return the operating system family."""
    if not user_agent:
        return "other"

    lowered = user_agent.lower()

    if "android" in lowered:
        return "android"

    if "iphone" in lowered or "ipad" in lowered or "ipod" in lowered:
        return "ios"

    if "windows" in lowered:
        return "windows"

    if "mac os" in lowered or "macintosh" in lowered:
        return "macos"

    if "cros" in lowered:
        return "chromeos"

    if "linux" in lowered:
        return "linux"

    return "other"


def _is_ios_webview(user_agent: str) -> bool:
    lowered = user_agent.lower()

    if _IOS_WEBKIT_TOKEN not in lowered:
        return False

    return not any(token in lowered for token in _IOS_SAFARI_TOKENS)


def _is_tablet(user_agent: str) -> bool:
    lowered = user_agent.lower()

    if "ipad" in lowered:
        return True

    if "android" in lowered and "mobile" not in lowered:
        return True

    return "tablet" in lowered


def detect_browser(user_agent: str | None) -> str:
    """Return the browser family."""
    if not user_agent:
        return "other"

    lowered = user_agent.lower()

    if _ANDROID_WEBVIEW_TOKEN in lowered:
        return "webview"

    for browser, signatures in BROWSER_SIGNATURES:
        if any(signature in lowered for signature in signatures):
            return browser

    return "other"


def classify_client(user_agent: str | None) -> ClientContext:
    """Classify a visitor's device from the request user agent.

    An absent user agent is treated as a bot, because a request without one
    is never a real visitor tapping a link.
    """
    bot = is_bot(user_agent)
    source_app = detect_source_app(user_agent)
    operating_system = detect_os(user_agent)
    lowered = (user_agent or "").lower()

    is_mobile = operating_system in {"android", "ios"} and not _is_tablet(user_agent or "")

    in_app_webview = False

    if not bot and source_app:
        in_app_webview = True

    if not bot and operating_system == "android" and _ANDROID_WEBVIEW_TOKEN in lowered:
        in_app_webview = True

    if not bot and operating_system == "ios" and _is_ios_webview(user_agent or ""):
        in_app_webview = True

    if bot:
        device_type = "bot"
    elif _is_tablet(user_agent or ""):
        device_type = "tablet"
    elif is_mobile:
        device_type = "mobile"
    else:
        device_type = "desktop"

    return ClientContext(
        os=operating_system,
        is_mobile=is_mobile,
        is_in_app_webview=in_app_webview,
        source_app=source_app,
        is_bot=bot,
        device_type=device_type,
        browser=detect_browser(user_agent),
    )
