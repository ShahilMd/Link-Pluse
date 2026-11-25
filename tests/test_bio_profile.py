"""The bio page profile API: claim, read and update a public page."""

import pytest
from sqlalchemy import select

from app.models import BioProfile


def _claim(client, username="shahil", **fields):
    response = client.put(
        "/api/v1/bio/profile",
        json={"username": username, **fields},
    )

    return response


def test_claiming_a_page_returns_201_with_defaults(client, test_connection):
    response = _claim(client, "Shahil")

    assert response.status_code == 201, response.text

    body = response.json()

    # Usernames are case insensitive, so the stored form is lowercase.
    assert body["username"] == "shahil"
    assert body["status"] == "draft"
    assert body["theme"] == {"preset": "midnight", "overrides": {}}
    assert body["social_icons"] == []
    assert body["blocks"] == []
    assert isinstance(body["id"], int)

    stored = test_connection.execute(
        select(BioProfile.status, BioProfile.username).where(
            BioProfile.id == body["id"]
        )
    ).one()

    assert stored.status == "draft"
    assert stored.username == "shahil"


def test_claiming_twice_updates_the_same_page(client):
    first = _claim(client, "shahil")

    assert first.status_code == 201, first.text

    second = client.put(
        "/api/v1/bio/profile",
        json={"display_name": "Shahil", "bio": "Links that open the app."},
    )

    assert second.status_code == 200, second.text

    body = second.json()

    assert body["id"] == first.json()["id"]
    assert body["username"] == "shahil"
    assert body["display_name"] == "Shahil"
    assert body["bio"] == "Links that open the app."


def test_an_omitted_field_keeps_its_value(client):
    _claim(client, "shahil", display_name="Shahil", bio="First bio")

    response = client.put(
        "/api/v1/bio/profile",
        json={"display_name": "Shahil K"},
    )

    assert response.status_code == 200, response.text

    body = response.json()

    assert body["display_name"] == "Shahil K"
    # A form that only touched the name must not blank the bio.
    assert body["bio"] == "First bio"


def test_an_explicit_null_clears_a_field(client):
    _claim(client, "shahil", bio="First bio")

    response = client.put("/api/v1/bio/profile", json={"bio": None})

    assert response.status_code == 200, response.text
    assert response.json()["bio"] is None


def test_the_page_is_readable_after_it_is_claimed(client):
    _claim(client, "shahil", display_name="Shahil")

    response = client.get("/api/v1/bio/profile")

    assert response.status_code == 200, response.text

    body = response.json()

    assert body["username"] == "shahil"
    assert body["display_name"] == "Shahil"


def test_the_page_is_404_before_it_is_claimed(client):
    response = client.get("/api/v1/bio/profile")

    assert response.status_code == 404, response.text


def test_the_page_endpoints_require_a_token(anonymous_client):
    assert anonymous_client.get("/api/v1/bio/profile").status_code == 401
    assert anonymous_client.put(
        "/api/v1/bio/profile",
        json={"username": "shahil"},
    ).status_code == 401
    assert anonymous_client.get(
        "/api/v1/bio/username-available", params={"u": "shahil"}
    ).status_code == 401


def test_a_username_claimed_by_another_creator_returns_409(client_factory):
    first = client_factory(user_id="creator-one", email="one@links.test")
    second = client_factory(user_id="creator-two", email="two@links.test")

    assert _claim(first, "shahil").status_code == 201
    response = _claim(second, "Shahil")

    assert response.status_code == 409, response.text
    assert response.json()["detail"] == "That username is already taken."


def test_renaming_to_a_taken_username_keeps_the_old_one(client_factory):
    first = client_factory(user_id="creator-one", email="one@links.test")
    second = client_factory(user_id="creator-two", email="two@links.test")

    _claim(first, "taken_name")
    _claim(second, "my_name")

    response = second.put(
        "/api/v1/bio/profile", json={"username": "taken_name"}
    )

    assert response.status_code == 409, response.text

    still_theirs = second.get("/api/v1/bio/profile")

    assert still_theirs.json()["username"] == "my_name"


@pytest.mark.parametrize(
    "username",
    [
        "ab",
        "a" * 31,
        "bad name",
        "bad-name",
        "üser",
        "api",
        "admin",
        "u",
        "health",
        "bio",
    ],
)
def test_invalid_or_reserved_usernames_are_rejected(client, username):
    response = _claim(client, username)

    assert response.status_code == 422, response.text

    errors = response.json()["detail"]

    assert any(error["loc"] == ["body", "username"] for error in errors)

    assert client.get("/api/v1/bio/profile").status_code == 404


def test_username_availability_reports_free_taken_reserved_and_invalid(
    client_factory,
):
    first = client_factory(user_id="creator-one", email="one@links.test")
    second = client_factory(user_id="creator-two", email="two@links.test")

    def ask(client, username: str) -> dict:
        return client.get(
            "/api/v1/bio/username-available", params={"u": username}
        ).json()

    assert ask(second, "fresh_name") == {
        "available": True,
        "reason": None,
        "message": None,
    }

    _claim(first, "their_page")

    taken = ask(second, "their_page")

    assert taken["available"] is False
    assert taken["reason"] == "taken"

    reserved = ask(second, "api")

    assert reserved["available"] is False
    assert reserved["reason"] == "reserved"

    invalid = ask(second, "a")

    assert invalid["available"] is False
    assert invalid["reason"] == "invalid"


def test_the_creators_own_username_is_available_to_them(client):
    _claim(client, "shahil")

    body = client.get(
        "/api/v1/bio/username-available", params={"u": "shahil"}
    ).json()

    assert body["available"] is True


def test_an_unverified_creator_cannot_claim_a_page(client_factory):
    unverified = client_factory(
        user_id="unverified-creator",
        email="unverified@links.test",
        email_verified=False,
    )

    response = _claim(unverified, "unverified_page")

    assert response.status_code == 403, response.text
    assert "Verify your email" in response.json()["detail"]


def test_a_creator_never_sees_another_creators_page(client_factory):
    first = client_factory(user_id="creator-one", email="one@links.test")
    second = client_factory(user_id="creator-two", email="two@links.test")

    _claim(first, "creator_one_page")

    response = second.get("/api/v1/bio/profile")

    # A page is only ever addressed through its owner, so the other creator
    # has no page and learns nothing about this one.
    assert response.status_code == 404, response.text


def test_social_icons_are_validated(client):
    _claim(client, "shahil")

    response = client.put(
        "/api/v1/bio/profile",
        json={
            "social_icons": [
                {"platform": "instagram", "url": "https://instagram.com/shahil"},
                {"platform": "email", "url": "hi@shahil.dev"},
            ]
        },
    )

    assert response.status_code == 200, response.text
    assert response.json()["social_icons"] == [
        {"platform": "instagram", "url": "https://instagram.com/shahil"},
        {"platform": "email", "url": "mailto:hi@shahil.dev"},
    ]


@pytest.mark.parametrize(
    "icons, field",
    [
        (
            [
                {"platform": "website", "url": f"https://example.com/{index}"}
                for index in range(9)
            ],
            "social_icons",
        ),
        ([{"platform": "myspace", "url": "https://example.com"}], "platform"),
        (
            [{"platform": "website", "url": "javascript:alert(1)"}],
            "url",
        ),
        (
            [{"platform": "instagram", "url": "mailto:hi@example.com"}],
            "url",
        ),
        (
            [{"platform": "website", "url": "https://links.test/loop"}],
            "url",
        ),
    ],
)
def test_invalid_social_icons_are_rejected(client, icons, field):
    response = client.put(
        "/api/v1/bio/profile",
        json={"username": "shahil", "social_icons": icons},
    )

    assert response.status_code == 422, response.text

    locations = [tuple(error["loc"]) for error in response.json()["detail"]]

    assert any(field in location for location in locations), locations


@pytest.mark.parametrize(
    "avatar_url",
    [
        "javascript:alert(1)",
        "http://127.0.0.1/avatar.png",
        "https://user:pass@example.com/avatar.png",
        "https://links.test/avatar.png",
    ],
)
def test_a_dangerous_avatar_url_is_rejected(client, avatar_url):
    response = client.put(
        "/api/v1/bio/profile",
        json={"username": "shahil", "avatar_url": avatar_url},
    )

    assert response.status_code == 422, response.text


def test_an_oversized_theme_override_is_rejected(client):
    response = client.put(
        "/api/v1/bio/profile",
        json={
            "username": "shahil",
            "theme": {"preset": "midnight", "overrides": {"text": "x" * 5000}},
        },
    )

    assert response.status_code == 422, response.text


def test_the_theme_is_stored_and_returned(client):
    response = client.put(
        "/api/v1/bio/profile",
        json={"username": "shahil", "theme": {"preset": "mono"}},
    )

    assert response.status_code == 201, response.text
    assert response.json()["theme"] == {"preset": "mono", "overrides": {}}


def test_a_page_can_be_published_and_hidden_again(client):
    _claim(client, "shahil")

    published = client.put("/api/v1/bio/profile", json={"status": "published"})

    assert published.status_code == 200, published.text
    assert published.json()["status"] == "published"

    hidden = client.put("/api/v1/bio/profile", json={"status": "draft"})

    assert hidden.json()["status"] == "draft"


def test_an_unknown_status_is_rejected(client):
    response = client.put(
        "/api/v1/bio/profile",
        json={"username": "shahil", "status": "archived"},
    )

    assert response.status_code == 422, response.text


def test_concurrent_username_claim_has_exactly_one_winner(test_engine, signing_key):
    """Two creators claiming one username at the same instant.

    The unique constraint, not an application pre-check, decides the
    winner (DATABASE_SCHEMA.md section 2, invariant 2).
    """
    import threading

    from fastapi.testclient import TestClient
    from sqlalchemy import text
    from sqlalchemy.orm import Session

    from app.database import get_db
    from app.main import app

    from conftest import make_token

    tokens = [
        make_token(signing_key, user_id="race-one", email="race-one@links.test"),
        make_token(signing_key, user_id="race-two", email="race-two@links.test"),
    ]

    def override_get_db():
        session = Session(test_engine)

        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db

    statuses: list[int] = []
    barrier = threading.Barrier(2)

    def claim(token: str) -> None:
        with TestClient(
            app, headers={"Authorization": f"Bearer {token}"}
        ) as test_client:
            barrier.wait(timeout=10)
            response = test_client.put(
                "/api/v1/bio/profile",
                json={"username": "race_page"},
            )
            statuses.append(response.status_code)

    threads = [threading.Thread(target=claim, args=(token,)) for token in tokens]

    try:
        for thread in threads:
            thread.start()

        for thread in threads:
            thread.join(timeout=30)
    finally:
        app.dependency_overrides.pop(get_db, None)

        with test_engine.begin() as connection:
            connection.execute(
                text("DELETE FROM bio_profiles WHERE username = 'race_page'")
            )
            connection.execute(
                text(
                    "DELETE FROM users WHERE auth_user_id IN ('race-one', 'race-two')"
                )
            )

    assert sorted(statuses) == [201, 409], statuses
