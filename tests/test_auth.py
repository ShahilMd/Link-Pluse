"""Authentication and ownership tests.

These cover the launch gate FR-01 and FR-02: only a verified creator can
manage links, and one creator can never see or touch another creator's
resources.
"""

import time

import jwt
import pytest

from conftest import make_token


def _create(client, **payload):
    body = {"original_url": "https://example.com"}
    body.update(payload)

    response = client.post("/api/v1/links", json=body)

    assert response.status_code == 201, response.text

    return response.json()


def test_creating_a_link_without_a_token_is_rejected(anonymous_client):
    response = anonymous_client.post(
        "/api/v1/links",
        json={"original_url": "https://example.com"},
    )

    assert response.status_code == 401, response.text
    assert response.json()["detail"] == "Authentication required."


def test_a_malformed_token_is_rejected(anonymous_client):
    response = anonymous_client.post(
        "/api/v1/links",
        json={"original_url": "https://example.com"},
        headers={"Authorization": "Bearer not-a-real-token"},
    )

    assert response.status_code == 401, response.text


def test_a_token_with_the_wrong_scheme_is_rejected(anonymous_client):
    response = anonymous_client.post(
        "/api/v1/links",
        json={"original_url": "https://example.com"},
        headers={"Authorization": "Basic abc123"},
    )

    assert response.status_code == 401, response.text


def test_an_expired_token_is_rejected(client_factory, signing_key):
    token = make_token(signing_key, expires_in=-60)

    from fastapi.testclient import TestClient

    from app.main import app

    with TestClient(
        app, headers={"Authorization": f"Bearer {token}"}
    ) as anonymous:
        response = anonymous.post(
            "/api/v1/links",
            json={"original_url": "https://example.com"},
        )

    assert response.status_code == 401, response.text


def test_a_token_signed_by_another_key_is_rejected(signing_key):
    """A token signed with a key the auth server does not publish is refused."""
    from cryptography.hazmat.primitives.asymmetric import rsa

    from fastapi.testclient import TestClient

    from app.main import app

    rogue_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)

    now = int(time.time())

    token = jwt.encode(
        {
            "sub": "attacker",
            "email": "attacker@example.com",
            "emailVerified": True,
            "iat": now,
            "exp": now + 3600,
            "iss": "https://auth.links.test",
            "aud": "https://auth.links.test",
        },
        rogue_key,
        algorithm="RS256",
        headers={"kid": "test-signing-key"},
    )

    with TestClient(
        app, headers={"Authorization": f"Bearer {token}"}
    ) as anonymous:
        response = anonymous.post(
            "/api/v1/links",
            json={"original_url": "https://example.com"},
        )

    assert response.status_code == 401, response.text


def test_a_token_for_another_audience_is_rejected(signing_key):
    from fastapi.testclient import TestClient

    from app.main import app

    token = make_token(signing_key, audience="https://someone-else.test")

    with TestClient(
        app, headers={"Authorization": f"Bearer {token}"}
    ) as anonymous:
        response = anonymous.post(
            "/api/v1/links",
            json={"original_url": "https://example.com"},
        )

    assert response.status_code == 401, response.text


def test_an_unverified_account_cannot_create_links(client_factory):
    unverified = client_factory(
        user_id="unverified-user",
        email="unverified@links.test",
        email_verified=False,
    )

    response = unverified.post(
        "/api/v1/links",
        json={"original_url": "https://example.com"},
    )

    assert response.status_code == 403, response.text
    assert "Verify your email" in response.json()["detail"]


def test_listing_links_requires_a_token(anonymous_client):
    assert anonymous_client.get("/api/v1/links").status_code == 401


def test_listing_links_returns_only_the_callers_links(client_factory):
    first = client_factory(user_id="creator-one", email="one@links.test")
    second = client_factory(user_id="creator-two", email="two@links.test")

    mine = _create(first, alias="mine-link")
    _create(second, alias="their-link")

    response = first.get("/api/v1/links")

    assert response.status_code == 200, response.text

    body = response.json()

    assert [item["short_code"] for item in body["items"]] == ["mine-link"]
    assert body["next_cursor"] is None

    other = second.get("/api/v1/links")

    assert [item["short_code"] for item in other.json()["items"]] == ["their-link"]


def test_a_link_of_another_creator_is_not_visible(client_factory):
    first = client_factory(user_id="creator-one", email="one@links.test")
    second = client_factory(user_id="creator-two", email="two@links.test")

    theirs = _create(second, alias="their-link")

    response = first.get(f"/api/v1/links/{theirs['id']}")

    # The response must not disclose that the link exists.
    assert response.status_code == 404, response.text


def test_the_analytics_of_another_creator_are_not_visible(client_factory):
    first = client_factory(user_id="creator-one", email="one@links.test")
    second = client_factory(user_id="creator-two", email="two@links.test")

    theirs = _create(second, alias="their-link")

    response = first.get(f"/api/v1/links/{theirs['id']}/analytics")

    assert response.status_code == 404, response.text


def test_the_account_is_mirrored_once_and_reused(client, test_connection):
    from sqlalchemy import func, select

    from app.models import User

    _create(client, alias="first-link")
    _create(client, alias="second-link")

    count = test_connection.execute(select(func.count()).select_from(User)).scalar_one()

    assert count == 1, "The account must be mirrored exactly once."


def test_the_signed_in_account_can_be_read(client):
    response = client.get("/api/v1/links/me")

    assert response.status_code == 200, response.text

    body = response.json()

    assert body["email"] == "creator@links.test"
    assert body["email_verified"] is True
    assert body["plan"] == "free"


def test_the_public_redirect_needs_no_token(client, anonymous_client):
    created = _create(client, alias="public-link")

    response = anonymous_client.get(
        f"/{created['short_code']}",
        follow_redirects=False,
    )

    assert response.status_code == 302, response.text


def test_the_key_set_is_refetched_for_an_unknown_key_id(monkeypatch):
    """A rotation must not lock out tokens signed with the new key."""
    from app.auth.jwks import JwksCache

    cache = JwksCache("https://auth.links.test/api/auth/jwks")

    calls = {"count": 0}

    def fake_fetch(self):
        calls["count"] += 1
        return {"test-signing-key": object()}

    monkeypatch.setattr(JwksCache, "_fetch", fake_fetch)

    cache.get_signing_key("test-signing-key")

    assert calls["count"] == 1

    # An unknown key id triggers exactly one refresh.
    with pytest.raises(Exception):
        cache.get_signing_key("rotated-key")

    assert calls["count"] == 2
