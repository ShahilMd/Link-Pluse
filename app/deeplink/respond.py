"""Response builders for the deep linking engine.

Every builder here runs on the redirect hot path, so the output is small,
inline and free of external requests.
"""

from __future__ import annotations

from html import escape
from urllib.parse import parse_qsl, quote, urlencode, urlsplit, urlunsplit

#: Actions recorded on the click event.
ACTION_NONE = "none"
ACTION_ANDROID_INTENT = "android_intent"
ACTION_IOS_INTERSTITIAL = "ios_interstitial"
ACTION_INTERSTITIAL_TAP = "interstitial_tap"
ACTION_WEB_FALLBACK = "web_fallback"

VALID_ACTIONS = frozenset(
    {
        ACTION_INTERSTITIAL_TAP,
        ACTION_WEB_FALLBACK,
    }
)


def merge_query_params(destination: str, extra_query: str | None) -> str:
    """Merge the short link query onto the destination.

    Parameters already present on the destination win, so a creator can
    always override a tracking default.
    """
    if not extra_query:
        return destination

    extra_pairs = parse_qsl(extra_query, keep_blank_values=True)

    if not extra_pairs:
        return destination

    parts = urlsplit(destination)
    existing = dict(parse_qsl(parts.query, keep_blank_values=True))

    merged = {**{key: value for key, value in extra_pairs}, **existing}

    return urlunsplit(
        (parts.scheme, parts.netloc, parts.path, urlencode(merged), parts.fragment)
    )


def build_intent_url(destination: str, package: str) -> str:
    """Build an Android intent URL that opens a destination in an app.

    The intent escapes most in-app browsers. When the app is not installed
    the browser fallback URL is used instead.
    """
    parts = urlsplit(destination)

    target = parts.netloc + parts.path

    if parts.query:
        target = f"{target}?{parts.query}"

    fallback = quote(destination, safe="")

    return (
        f"intent://{target}"
        f"#Intent;package={package};scheme={parts.scheme};"
        f"S.browser_fallback_url={fallback};end"
    )


INTERSTITIAL_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex">
<title>Opening {display_name}</title>
<style>
  html,body{{margin:0;padding:0;height:100%;background:#0b0d12;color:#f2f4f8;
    font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif}}
  .wrap{{display:flex;flex-direction:column;align-items:center;justify-content:center;
    min-height:100%;padding:24px;text-align:center;gap:20px}}
  .glyph{{width:72px;height:72px;border-radius:20px;display:flex;align-items:center;
    justify-content:center;background:#6c4df6;color:#fff;font-size:30px;font-weight:700}}
  h1{{font-size:20px;margin:0;font-weight:600}}
  p{{margin:0;color:#9aa3b2;font-size:15px;line-height:1.5}}
  .btn{{display:inline-block;background:#6c4df6;color:#fff;text-decoration:none;
    padding:14px 26px;border-radius:999px;font-weight:600;font-size:16px}}
  .alt{{color:#9aa3b2;font-size:14px}}
  .badge{{position:fixed;bottom:10px;left:0;right:0;text-align:center;
    font-size:11px;color:#5c6472}}
</style>
</head>
<body>
<div class="wrap" id="lp" data-scheme="{scheme}" data-web="{web}" data-name="{display_name}">
  <div class="glyph">{initial}</div>
  <h1>Open in {display_name}</h1>
  <p>This link opens in the {display_name} app when it is installed.</p>
  <a class="btn" id="open" href="{scheme}">Open the {display_name} app</a>
  <a class="alt" href="{web}">Continue in the browser</a>
</div>
<div class="badge">by LinkPulse</div>
<script>
(function () {{
  var el = document.getElementById('lp');
  var scheme = el.getAttribute('data-scheme');
  var web = el.getAttribute('data-web');
  var started = Date.now();
  var opened = false;
  function cancelIfOpened() {{
    if (Date.now() - started < 4000) {{ opened = true; }}
  }}
  document.addEventListener('visibilitychange', cancelIfOpened);
  window.addEventListener('pagehide', cancelIfOpened);
  window.addEventListener('blur', cancelIfOpened);
  try {{ window.location = scheme; }} catch (error) {{}}
  setTimeout(function () {{
    if (!opened) {{ window.location = web; }}
  }}, 1500);
}})();
</script>
</body>
</html>
"""


def render_interstitial(
    *,
    display_name: str,
    scheme: str,
    web_url: str,
) -> str:
    """Render the iOS interstitial page.

    The page attempts the app scheme immediately, falls back to the web when
    the app is missing, and always shows a manual button.
    """
    return INTERSTITIAL_TEMPLATE.format(
        display_name=escape(display_name),
        scheme=escape(scheme, quote=True),
        web=escape(web_url, quote=True),
        initial=escape(display_name[:1].upper() or "?"),
    )


OG_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>{title}</title>
<meta property="og:type" content="website">
<meta property="og:title" content="{title}">
<meta property="og:description" content="{description}">
<meta property="og:image" content="{image}">
<meta property="og:url" content="{url}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{title}">
<meta name="twitter:description" content="{description}">
<meta name="twitter:image" content="{image}">
<meta name="robots" content="noindex">
</head>
<body>
<p><a href="{url}">{title}</a></p>
</body>
</html>
"""


def render_og_metadata(
    *,
    title: str,
    description: str,
    image: str,
    url: str,
) -> str:
    """Render the metadata document crawlers receive instead of a redirect."""
    return OG_TEMPLATE.format(
        title=escape(title),
        description=escape(description),
        image=escape(image, quote=True),
        url=escape(url, quote=True),
    )
