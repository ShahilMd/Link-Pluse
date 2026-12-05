# LinkPulse — Deep Linking Engine Specification

**Version:** 1.0 · **Date:** November 22, 2026 · **Status:** Design for implementation. Behavior of third-party apps changes without notice; every adapter ships with a device-test checklist.

Related: [Product vision](PRODUCT_VISION.md), [Architecture](ARCHITECTURE.md), [Analytics spec](ANALYTICS_SPEC.md), [Database schema](DATABASE_SCHEMA.md).

---

## 1. Problem anatomy — why links open in sandbox browsers

When a user taps `https://youtube.com/watch?v=X` inside Instagram DMs, the OS never gets a chance to route it: **the source app renders the URL in its own WebView** (WKWebView on iOS, Android System WebView). Inside a WebView:

- The destination's **Universal Links / App Links do not trigger** (OS-level app routing is bypassed for web content loaded in-app).
- The user has **no session** — logged out of YouTube/Instagram/Spotify in that WebView.
- No share sheet, no app features, high bounce.

UA fingerprints of common in-app browsers (detection inputs, kept in a versioned table):

| Source app | UA substring signals |
| --- | --- |
| Instagram | `Instagram` (e.g. `... Instagram 312.1.0.34.111 Android ...`) |
| Facebook / Messenger | `FBAN`, `FBAV`, `FB_IAB`, `FBIOS`, `Messenger` |
| TikTok | `BytedanceWebview`, `musical_ly`, `TikTok` |
| X / Twitter | `Twitter for iPhone`, `TwitterAndroid`, `Twitter` |
| Snapchat | `Snapchat` |
| LinkedIn | `LinkedInApp` |
| WhatsApp | `WhatsApp` (in preview crawler); in-app taps use OS handler |
| Telegram | `TelegramBot` (crawler); in-app browser varies |
| Generic Android WebView | `; wv)`, `Version/4.0 ... Chrome/xx Mobile` |
| Generic iOS WebView | `AppleWebKit` present **without** `Safari` token |

## 2. The solution — smart redirect pipeline

A LinkPulse short link (`GET lnkpls.me/{code}`) does **not** blindly 302. It runs this bounded pipeline (target: p95 ≤ 300 ms total):

```
Request ──► 1. Resolve code → link (missing → generic 404, lookup error → 503)
        ──► 2. Classify the client from the UA (§6):
        │       • bot/crawler → serve OG preview HTML (§7), record the
        │         event with is_bot = true, stop
        │       • in-app web view (source app detected, or Android "wv")
        │       • ordinary browser
        ──► 3. Classify the destination against the adapter registry (§3).
        │       No match, or deep linking is off for this link → plain 302
        ──► 4. Choose the response:
        │       • Android + in-app web view → 302 to an intent:// URL that
        │         escapes the web view into the target app
        │       • iOS + in-app web view → 200 interstitial page that
        │         attempts the app scheme and offers a manual button
        │       • everything else → plain 302 to the destination
        ──► 5. Record one click event with the parsed client facts and the
                deep link action that was taken
```

**Why only in-app web views are routed.** In an ordinary browser the
destination URL already opens the right app: iOS uses Universal Links and
Android uses App Links. Replacing that with an intent URL or an interstitial
would be slower and would break the platforms' own attribution and
analytics. The web view is the only context where the platform links do not
work, because the OS never gets to route the URL. So LinkPulse only steps
in where the plain redirect actually fails.

**Key insight:** on Android, `intent://` URLs escape most WebViews natively. On iOS there is **no reliable silent escape** from arbitrary WebViews — we attempt the app scheme (iOS shows a system "Open in App?" prompt), and always render a manual fallback. This is an honest platform limitation and is documented to creators.

## 3. Platform adapter registry

Rules are **config-driven**: a versioned registry (JSON in repo at first, mirrored to `deep_link_rules` table when an admin UI exists) so scheme changes ship without schema migrations. Each adapter:

```python
class PlatformAdapter(TypedDict):
    platform: str                 # "youtube"
    url_patterns: list[str]       # regexes on destination URL
    content_type: str             # "video" | "profile" | "post" | "track" | "generic"
    ios_scheme: str | None        # template, e.g. "youtube://watch?v={video_id}"
    android_intent: str | None    # template, see §4
    android_package: str | None   # "com.google.android.youtube"
    universal_link_supported: bool
    web_fallback: str             # usually the original URL
    store_fallback: dict[str, str]  # {"ios": itunes URL, "android": market URL}
    enabled: bool
    priority: int                 # first match wins
```

### 3.1 v1 adapters (all "verify on real device before enabling")

The registry is data, not code: `app/deeplink/adapters.json`, validated on
load by `app/deeplink/registry.py`. An adapter is only reachable while
`enabled` is true, so a rule can be withdrawn without a release.

| Platform | Destination patterns | iOS scheme | Android package | State |
| --- | --- | --- | --- | --- |
| YouTube | `youtube.com/watch?v={id}`, `youtu.be/{id}`, `/shorts/{id}`, `/channel/{id}`, `/@{handle}` | `youtube://watch?v={id}` | `com.google.android.youtube` | enabled |
| Instagram | `instagram.com/{user}`, `/p/{code}`, `/reel/{code}`, `instagr.am/p/{code}` | `instagram://user?username={u}`, `instagram://media?id={media_id}` | `com.instagram.android` | enabled |
| Spotify | `open.spotify.com/{kind}/{id}` | `spotify://{kind}/{id}` | `com.spotify.music` | enabled |
| X / Twitter | `x.com/{user}/status/{id}`, `x.com/{user}` | `twitter://status?id={id}`, `twitter://user?screen_name={u}` | `com.twitter.android` | enabled |
| TikTok | `tiktok.com/@{u}/video/{id}`, `vm.tiktok.com/{id}`, `tiktok.com/@{u}` | `snssdk1233://aweme/detail/{id}` | `com.zhiliaoapp.musically` | enabled |
| WhatsApp | `wa.me/{phone}`, `api.whatsapp.com/send?phone=` | `whatsapp://send?phone={phone}` | `com.whatsapp` | enabled |
| Telegram | `t.me/{name}` | `tg://resolve?domain={name}` | `org.telegram.messenger` | enabled |
| Amazon India | `amazon.in/dp/{asin}` | web fallback | `in.amazon.mShop.android.shopping` | enabled |
| Flipkart | `flipkart.com/.../p/{pid}` | web fallback | `com.flipkart.android` | enabled |
| Facebook | `facebook.com/{page}` | needs a numeric page id | `com.facebook.katana` | **disabled** |

An adapter may declare a per-target `derive` step. Instagram posts use it to
turn the post short code into the numeric media id that
`instagram://media?id=` needs.

### 3.2 Instagram shortcode → media ID

`instagram://media?id=` needs the **numeric** media ID, but share URLs carry a base64-ish shortcode. Conversion (verify against live posts; keep unit-tested):

```python
ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_"

def shortcode_to_media_id(shortcode: str) -> int:
    media_id = 0
    for ch in shortcode:
        media_id = media_id * 64 + ALPHABET.index(ch)
    return media_id
```

If conversion proves unreliable for new post types, fall back to `instagram://` (opens app home) — degraded but better than a logged-out WebView.

## 4. Android intent URL construction

Format:

```
intent://<host><path>#Intent;package=<pkg>;scheme=https;S.browser_fallback_url=<urlencoded web URL>;end
```

YouTube example:

```
intent://www.youtube.com/watch?v=dQw4w9WgXcQ#Intent;package=com.google.android.youtube;scheme=https;S.browser_fallback_url=https%3A%2F%2Fwww.youtube.com%2Fwatch%3Fv%3DdQw4w9WgXcQ;end
```

Behavior: app installed → opens in app. Not installed → `browser_fallback_url`. If package omitted and no app handles it, Chrome offers Play Store. **Always URL-encode the fallback.** Keep the original query string (UTM passthrough) in both the intent path and the fallback.

## 5. iOS interstitial strategy

Serve a minimal HTML page that:

```html
<script>
  var scheme = "{{ ios_scheme_url }}";
  var web    = "{{ web_fallback_url }}";
  var start  = Date.now();
  var opened = false;
  function cancelIfOpened() {
    if (Date.now() - start < 3000) opened = true;
  }
  document.addEventListener('visibilitychange', cancelIfOpened);
  window.addEventListener('pagehide', cancelIfOpened);
  window.location = scheme;                       // iOS shows "Open in App?" if installed
  setTimeout(function () {
    if (!opened) window.location = web;           // app not installed / user cancelled
  }, 1500);
</script>
<a href="{{ ios_scheme_url }}">Open in {{ platform_name }} app</a>
<a href="{{ web_fallback_url }}">Continue to website</a>
```

Requirements:

- **<50 KB total, zero external requests** (inline CSS/JS, no framework, no fonts) — this page is on the critical path of every tap.
- Manual "Open in app" button always visible (accessibility + when auto-attempt is suppressed).
- `visibilitychange`/`pagehide` cancel the fallback so users who accept the prompt never get bounced to web.
- Creator setting per link: `auto` (above) or `manual` (branded interstitial, tap to open).
- Never loop: if the WebView re-navigates here, honor `?no_dl=1` to force web.

## 6. Client classification (UA parsing)

Single module `app/deeplink/detect.py` (pure, unit-tested, no I/O):

```python
class ClientContext(TypedDict):
    os: str              # "ios" | "android" | "desktop" | "other"
    is_mobile: bool
    is_in_app_webview: bool
    source_app: str | None     # "instagram" | "facebook" | "tiktok" | ...
    is_bot: bool               # crawler/preview fetcher
    device_type: str           # "mobile" | "tablet" | "desktop" | "bot"
```

- Bot/crawler list: `WhatsApp`, `facebookexternalhit`, `Twitterbot`, `Slackbot`, `TelegramBot`, `Discordbot`, `Googlebot`, `bingbot`, `LinkedInBot`, `Applebot`, `Embedly`, `redditbot`. Extendable via config.
- Parsed values only are stored in analytics (PRD NFR-01). **Raw UA never persisted.**

## 7. Crawler / link-preview handling

Bots get **HTML with OpenGraph + Twitter Card meta**, not redirects and not deep links:

```html
<title>{{ og_title or link.title or destination host }}</title>
<meta property="og:title" content="...">
<meta property="og:description" content="...">
<meta property="og:image" content="{{ og_image or default_card }}">
<meta name="twitter:card" content="summary_large_image">
```

Per-link `og_title`/`og_description`/`og_image` fields are editable (P2/P3 feature); defaults derive from the destination host name. Bot hits are recorded with `is_bot = true` and excluded from creator-facing headline metrics.

## 8. Destination classification

`app/deeplink/classify.py`: pure function `classify(url) -> AdapterMatch | None`.

- Parse with `urllib.parse`; normalize host (strip `m.`, `www.`, lowercase).
- Try adapters in `priority` order; first regex match wins; extract named groups (`video_id`, `username`, …).
- Render templates with extracted fields; missing fields → treat as no match → web fallback.
- Reject destinations rejected by PRD FR-12 policy (no credentials, no loopback/private literals, no LinkPulse self-loops) — **before** any adapter runs. No server-side fetching of destinations, ever.

## 9. Analytics integration

Every redirect response records one event row with `deep_link_action`:

| Value | Meaning |
| --- | --- |
| `none` | Plain 302 (desktop, no adapter, toggle off, bot) |
| `android_intent` | Responded with `intent://` redirect |
| `ios_interstitial` | Served interstitial page |
| `interstitial_tap` | Beacon: user tapped "Open in app" on interstitial |
| `web_fallback` | Beacon: interstitial fell back to web |

The interstitial posts a fire-and-forget beacon (`POST /api/v1/events/beacon`, rate-limited, no auth, no body beyond `{code, action}`) so we can estimate **deep-link success ≈ ios_interstitial − web_fallback**. Label as estimate, never as verified humans.

## 10. Failure and edge-case matrix

| Case | Behavior |
| --- | --- |
| Unknown/disabled/deleted code | Generic 404 page, no event |
| HEAD request | Headers only, never counted |
| Bot/crawler | OG HTML, event with `is_bot=true` |
| App not installed (Android) | Intent fallback URL → web or Play Store |
| App not installed (iOS) | JS timeout → web fallback (or store link if creator opts in) |
| Malformed destination stored | 500 with alert; link force-disabled |
| Analytics write failure | Roll back event, **still redirect** (PRD FR-08) |
| Destination not HTTPS | Rejected at creation (FR-03/FR-12) |
| `?no_dl=1` present | Plain 302, loop guard |
| Query params on short URL | Merged onto destination (UTM passthrough), duplicates: destination wins |

## 11. Device-test matrix (gate before enabling each adapter)

Run on real devices per platform adapter: latest iOS Safari, iOS Instagram WebView, iOS WhatsApp, Android Chrome, Android Instagram WebView, Android WhatsApp, Android Telegram — with target app **installed** and **not installed**. Record results in the milestone evidence. An adapter ships `enabled=false` until its row is green.

## 12. Security & privacy notes

- Interstitial templates render through auto-escaping; all injected values (URLs, platform names) are server-validated against the adapter registry — **no user-controlled HTML/JS on the redirect path** (XSS on the short domain would be catastrophic).
- Rate-limit the beacon endpoint; it accepts no payload shaping responses.
- No fingerprinting: classification is UA-string-only, in-memory, discarded after parsing.
