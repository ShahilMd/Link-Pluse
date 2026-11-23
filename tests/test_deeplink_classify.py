"""Destination classification tests against the adapter registry."""

import pytest

from app.deeplink.classify import (
    classify,
    instagram_media_id_to_shortcode,
    instagram_shortcode_to_media_id,
)
from app.deeplink.registry import get_registry


def test_registry_loads_and_validates():
    registry = get_registry()

    assert registry.version == 1
    assert len(registry.adapters) >= 10


def test_registry_has_no_duplicate_platforms():
    platforms = [adapter.platform for adapter in get_registry().adapters]

    assert len(platforms) == len(set(platforms))


def test_youtube_video():
    match = classify("https://www.youtube.com/watch?v=dQw4w9WgXcQ")

    assert match is not None
    assert match.platform == "youtube"
    assert match.content_type == "video"
    assert match.values["video_id"] == "dQw4w9WgXcQ"
    assert match.ios_scheme == "youtube://watch?v=dQw4w9WgXcQ"
    assert match.android_package == "com.google.android.youtube"


def test_youtube_short_link():
    match = classify("https://youtu.be/dQw4w9WgXcQ")

    assert match is not None
    assert match.platform == "youtube"
    assert match.values["video_id"] == "dQw4w9WgXcQ"


def test_youtube_shorts():
    match = classify("https://www.youtube.com/shorts/dQw4w9WgXcQ")

    assert match is not None
    assert match.content_type == "video"


def test_youtube_channel_has_no_ios_scheme():
    match = classify("https://www.youtube.com/channel/UCuAXFkgsw1L7xaCfnd5JJOw")

    assert match is not None
    assert match.content_type == "channel"
    assert match.ios_scheme is None
    assert match.android_package == "com.google.android.youtube"


def test_instagram_post_derives_the_media_id():
    match = classify("https://www.instagram.com/p/C123abcdEFG_")

    assert match is not None
    assert match.platform == "instagram"
    assert match.content_type == "post"
    assert match.values["shortcode"] == "C123abcdEFG_"
    assert match.values["media_id"] == instagram_shortcode_to_media_id("C123abcdEFG_")
    assert match.ios_scheme == f"instagram://media?id={match.values['media_id']}"


def test_instagram_reel():
    match = classify("https://www.instagram.com/reel/C123abcdEFG_")

    assert match is not None
    assert match.platform == "instagram"
    assert match.content_type == "post"


def test_instagram_profile():
    match = classify("https://www.instagram.com/creator.name/")

    assert match is not None
    assert match.content_type == "profile"
    assert match.values["username"] == "creator.name"
    assert match.ios_scheme == "instagram://user?username=creator.name"


def test_instagram_shortcode_round_trip():
    media_id = instagram_shortcode_to_media_id("C123abcdEFG_")

    assert instagram_media_id_to_shortcode(int(media_id)) == "C123abcdEFG_"


def test_spotify_track():
    match = classify("https://open.spotify.com/track/4cOdK2wGLETKBW3PvgPWqT")

    assert match is not None
    assert match.platform == "spotify"
    assert match.ios_scheme == "spotify://track/4cOdK2wGLETKBW3PvgPWqT"
    assert match.android_package == "com.spotify.music"


def test_x_status():
    match = classify("https://x.com/creator/status/1234567890123456789")

    assert match is not None
    assert match.platform == "x"
    assert match.values["status_id"] == "1234567890123456789"
    assert match.ios_scheme == "twitter://status?id=1234567890123456789"


def test_tiktok_video():
    match = classify("https://www.tiktok.com/@creator/video/7300000000000000000")

    assert match is not None
    assert match.platform == "tiktok"
    assert match.values["video_id"] == "7300000000000000000"
    assert match.android_package == "com.zhiliaoapp.musically"


def test_whatsapp_chat():
    match = classify("https://wa.me/919876543210")

    assert match is not None
    assert match.platform == "whatsapp"
    assert match.ios_scheme == "whatsapp://send?phone=919876543210"
    assert match.android_package == "com.whatsapp"


def test_telegram_chat():
    match = classify("https://t.me/creatorchannel")

    assert match is not None
    assert match.platform == "telegram"
    assert match.ios_scheme == "tg://resolve?domain=creatorchannel"


def test_amazon_product():
    match = classify("https://www.amazon.in/dp/B0CX23V2ZK")

    assert match is not None
    assert match.platform == "amazon"
    assert match.android_package == "in.amazon.mShop.android.shopping"


@pytest.mark.parametrize(
    "url",
    [
        "https://example.com/page",
        "https://myownsite.com/blog/post-1",
        "https://notyoutube.com.evil.example/watch?v=dQw4w9WgXcQ",
        "https://example.com/watch?v=dQw4w9WgXcQ",
    ],
)
def test_unknown_destinations_do_not_match(url):
    assert classify(url) is None


def test_disabled_adapters_never_match():
    """Facebook stays disabled until the device matrix confirms it."""
    match = classify("https://www.facebook.com/SomePage")

    assert match is None


def test_every_enabled_adapter_compiles():
    import re

    for adapter in get_registry().adapters:
        for target in adapter.targets:
            re.compile(target.pattern)
