"""Client classification tests.

The fixtures cover the in-app browsers that create the problem, the crawlers
that must receive metadata instead of a redirect, and ordinary browsers.
"""

import pytest

from app.deeplink.detect import classify_client


INSTAGRAM_ANDROID = (
    "Mozilla/5.0 (Linux; Android 13; SM-S901B) AppleWebKit/537.36 (KHTML, like Gecko) "
    "Version/4.0 Chrome/119.0.0.0 Mobile Safari/537.36 Instagram 302.0.0.23.113 Android"
)
INSTAGRAM_IOS = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 "
    "(KHTML, like Gecko) Mobile/15E148 Instagram 300.0.0.0.0 (iPhone12,1; iOS 17_0; en_US)"
)
FACEBOOK_ANDROID = (
    "Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) "
    "Version/4.0 Chrome/119.0.0.0 Mobile Safari/537.36 [FB_IAB/FB4A;FBAV/450.0]"
)
MESSENGER_IOS = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 "
    "(KHTML, like Gecko) Mobile/15E148 [FBAN/FBIOS;FBAV/450.0]"
)
TIKTOK_ANDROID = (
    "Mozilla/5.0 (Linux; Android 12; SM-A125F) AppleWebKit/537.36 (KHTML, like Gecko) "
    "Version/4.0 Chrome/107.0.0.0 Mobile Safari/537.36 musical_ly 25.6.3"
)
X_ANDROID = (
    "Mozilla/5.0 (Linux; Android 13; SM-S908B) AppleWebKit/537.36 (KHTML, like Gecko) "
    "Version/4.0 Chrome/119.0.0.0 Mobile Safari/537.36 Twitter for Android 12.0"
)
SNAPCHAT_IOS = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 "
    "(KHTML, like Gecko) Mobile/15E148 Snapchat/12.0.0"
)
LINKEDIN_IOS = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 16_6 like Mac OS X) AppleWebKit/605.1.15 "
    "(KHTML, like Gecko) Mobile/15E148 LinkedInApp/420.0"
)
PINTEREST_IOS = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 "
    "(KHTML, like Gecko) Mobile/15E148 Pinterest/12.0"
)
REDDIT_IOS = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 "
    "(KHTML, like Gecko) Mobile/15E148 Reddit/2023.20.0"
)
ANDROID_WEBVIEW = (
    "Mozilla/5.0 (Linux; Android 11; moto g(30)) AppleWebKit/537.36 (KHTML, like Gecko) "
    "Version/4.0 Chrome/92.0.4515.115 Mobile Safari/537.36; wv"
)
CHROME_ANDROID = (
    "Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/119.0.0.0 Mobile Safari/537.36"
)
SAFARI_IOS = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 "
    "(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"
)
CHROME_WINDOWS = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/119.0.0.0 Safari/537.36"
)
SAFARI_MAC = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 "
    "(KHTML, like Gecko) Version/17.0 Safari/605.1.15"
)
FIREFOX_ANDROID = (
    "Mozilla/5.0 (Android 13; Mobile; rv:120.0) Gecko/120.0 Firefox/120.0"
)
SAMSUNG_INTERNET = (
    "Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 (KHTML, like Gecko) "
    "SamsungBrowser/23.0 Chrome/115.0.0.0 Mobile Safari/537.36"
)
IPAD_SAFARI = (
    "Mozilla/5.0 (iPad; CPU OS 17_0 like Mac OS X) AppleWebKit/605.1.15 "
    "(KHTML, like Gecko) Version/17.0 Safari/605.1.15"
)

BOT_AGENTS = [
    "WhatsApp/2.23.20.0 A",
    "facebookexternalhit/1.1 (+http://www.facebook.com/externalhit_uatext.php)",
    "Twitterbot/1.0",
    "Slackbot-LinkExpanding 1.0 (+https://api.slack.com/robots)",
    "TelegramBot (like TwitterBot)",
    "Googlebot/2.1 (+http://www.google.com/bot.html)",
    "bingbot/2.0 (+http://www.bing.com/bingbot.htm)",
    "LinkedInBot/1.0 (compatible; Mozilla/5.0; Jakarta Commons-HttpClient/3.1 +http://www.linkedin.com)",
    "Applebot/0.1; +http://www.apple.com/go/applebot",
    "Discordbot/2.0",
    "redditbot/1.0",
    "Mozilla/5.0 (compatible; Google-InspectionTool/1.0)",
]


@pytest.mark.parametrize(
    "user_agent, expected_app",
    [
        (INSTAGRAM_ANDROID, "instagram"),
        (INSTAGRAM_IOS, "instagram"),
        (FACEBOOK_ANDROID, "facebook"),
        (MESSENGER_IOS, "facebook"),
        (TIKTOK_ANDROID, "tiktok"),
        (X_ANDROID, "x"),
        (SNAPCHAT_IOS, "snapchat"),
        (LINKEDIN_IOS, "linkedin"),
        (PINTEREST_IOS, "pinterest"),
        (REDDIT_IOS, "reddit"),
    ],
)
def test_in_app_browsers_are_detected(user_agent, expected_app):
    context = classify_client(user_agent)

    assert context.source_app == expected_app
    assert context.is_in_app_webview is True
    assert context.is_bot is False


@pytest.mark.parametrize(
    "user_agent, expected_os, expected_mobile",
    [
        (INSTAGRAM_ANDROID, "android", True),
        (INSTAGRAM_IOS, "ios", True),
        (CHROME_ANDROID, "android", True),
        (SAFARI_IOS, "ios", True),
        (FIREFOX_ANDROID, "android", True),
        (SAMSUNG_INTERNET, "android", True),
        (CHROME_WINDOWS, "windows", False),
        (SAFARI_MAC, "macos", False),
        (IPAD_SAFARI, "ios", False),
    ],
)
def test_operating_system_detection(user_agent, expected_os, expected_mobile):
    context = classify_client(user_agent)

    assert context.os == expected_os
    assert context.is_mobile is expected_mobile


def test_ipad_is_a_tablet_not_a_phone():
    context = classify_client(IPAD_SAFARI)

    assert context.device_type == "tablet"
    assert context.is_mobile is False


def test_android_webview_is_detected_without_a_known_app():
    context = classify_client(ANDROID_WEBVIEW)

    assert context.is_in_app_webview is True
    assert context.source_app is None
    assert context.browser == "webview"


def test_ordinary_browsers_are_not_in_app_webviews():
    assert classify_client(CHROME_ANDROID).is_in_app_webview is False
    assert classify_client(SAFARI_IOS).is_in_app_webview is False
    assert classify_client(CHROME_WINDOWS).is_in_app_webview is False


@pytest.mark.parametrize("user_agent", BOT_AGENTS)
def test_crawlers_are_treated_as_bots(user_agent):
    context = classify_client(user_agent)

    assert context.is_bot is True
    assert context.device_type == "bot"


def test_missing_user_agent_is_treated_as_a_bot():
    context = classify_client(None)

    assert context.is_bot is True
    assert context.source_app is None


@pytest.mark.parametrize(
    "user_agent, expected_browser",
    [
        (CHROME_ANDROID, "chrome"),
        (CHROME_WINDOWS, "chrome"),
        (SAFARI_IOS, "safari"),
        (SAFARI_MAC, "safari"),
        (FIREFOX_ANDROID, "firefox"),
        (SAMSUNG_INTERNET, "samsung"),
        (ANDROID_WEBVIEW, "webview"),
    ],
)
def test_browser_detection(user_agent, expected_browser):
    assert classify_client(user_agent).browser == expected_browser
