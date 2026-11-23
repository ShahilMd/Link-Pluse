from sqlalchemy import select, func
from sqlalchemy.exc import IntegrityError

import pytest

from app.models import ShortLink


def test_create_short_link(client, test_connection):
    destination = "https://workxshahil.in"
    expected_url = "https://workxshahil.in/"

    response = client.post(
        "/api/v1/links",
        json={"original_url" : destination}
    )


    assert response.status_code == 201, response.text
    
    data = response.json()
    
    
      # Verify the API response.
    
    assert isinstance(data["id"], int)
    assert data["id"] > 0
    assert data["original_url"] == expected_url
    
    assert len(data["short_code"]) == 7
    assert data["short_code"].isascii()
    assert data["short_code"].isalnum()
    
    assert data["short_url"] == (
        f"https://links.test/{data["short_code"]}"
    )
    
    
    statment = select(
        ShortLink.original_url,
        ShortLink.short_code
    ).where(
        ShortLink.id == data["id"]
    )
    
    sorted_link = test_connection.execute(statment).one()
    
    assert sorted_link.original_url == expected_url
    assert sorted_link.short_code == data["short_code"]
    
    
def test_create_short_link_with_invalid_url(client,test_connection):
    
    count_statment = select(func.count()).select_from(ShortLink)
    
    count_before = test_connection.execute(count_statment).scalar_one()
    
    response = client.post(
        "/api/v1/links",
        json={"original_url": "not-a-valid-url"}
    )
    
    assert response.status_code == 422, response.text
    
    errors = response.json()["detail"]
    
    assert any(
        error["loc"] == ["body", "original_url"]
        for error in errors
    )
    
    
    count_after = test_connection.execute(count_statment).scalar_one()
    
    assert count_before == count_after
    
    

def test_create_short_link_requires_original_url(client, test_connection):
    count_statment = select(func.count()).select_from(ShortLink)
    
    count_before = test_connection.execute(count_statment).scalar_one()
    
    response = client.post(
        "/api/v1/links",
        json={}
    )
    
    assert response.status_code == 422, response.text
    
    errors = response.json()["detail"]
    
    assert any(
        error["loc"] ==  ["body", "original_url"]
        and error["type"] == "missing"
        for error in errors
    )
    
    
    count_after = test_connection.execute(count_statment).scalar_one()

    assert count_before == count_after


def test_short_url_uses_trusted_origin_not_request_host(client):
    """A forged Host header must not change the origin of the short URL."""
    response = client.post(
        "/api/v1/links",
        json={"original_url": "https://example.com"},
        headers={"Host": "attacker.example"},
    )

    assert response.status_code == 201, response.text

    assert response.json()["short_url"] == (
        f"https://links.test/{response.json()["short_code"]}"
    )


def test_create_short_link_with_custom_alias(client):
    response = client.post(
        "/api/v1/links",
        json={"original_url": "https://example.com", "alias": "My-Creator"},
    )

    assert response.status_code == 201, response.text

    data = response.json()

    # Aliases are normalized to lowercase.
    assert data["short_code"] == "my-creator"
    assert data["short_url"] == "https://links.test/my-creator"


def test_create_short_link_with_taken_alias_returns_conflict(client):
    first = client.post(
        "/api/v1/links",
        json={"original_url": "https://example.com", "alias": "duplicate"},
    )

    assert first.status_code == 201, first.text

    second = client.post(
        "/api/v1/links",
        json={"original_url": "https://example.org", "alias": "duplicate"},
    )

    assert second.status_code == 409, second.text
    assert second.json()["detail"] == "That alias is already taken."


@pytest.mark.parametrize(
    "alias",
    ["ab", "a" * 13, "bad alias", "bad_alias", "üser", "api", "health", "u"],
)
def test_create_short_link_with_invalid_alias_is_rejected(client, alias):
    response = client.post(
        "/api/v1/links",
        json={"original_url": "https://example.com", "alias": alias},
    )

    assert response.status_code == 422, response.text

    errors = response.json()["detail"]

    assert any(
        error["loc"] == ["body", "alias"]
        for error in errors
    )


@pytest.mark.parametrize(
    "destination",
    [
        "http://127.0.0.1:8080/secret",
        "http://localhost/admin",
        "http://192.168.1.10/x",
        "http://10.0.0.5/x",
        "http://169.254.169.254/latest/meta-data",
        "https://user:pass@example.com/x",
        "https://links.test/loop",
    ],
)
def test_create_short_link_rejects_blocked_destinations(client, test_connection, destination):
    count_statment = select(func.count()).select_from(ShortLink)

    count_before = test_connection.execute(count_statment).scalar_one()

    response = client.post(
        "/api/v1/links",
        json={"original_url": destination},
    )

    assert response.status_code == 422, response.text

    count_after = test_connection.execute(count_statment).scalar_one()

    assert count_before == count_after


def test_create_short_link_rejects_non_http_scheme(client):
    response = client.post(
        "/api/v1/links",
        json={"original_url": "ftp://example.com/file"},
    )

    assert response.status_code == 422, response.text


def test_create_short_link_retries_after_generated_code_collision(client, monkeypatch):
    """A generated-code collision must be retried, not surfaced to the creator."""
    first = client.post(
        "/api/v1/links",
        json={"original_url": "https://example.com", "alias": "collides"},
    )

    assert first.status_code == 201, first.text

    codes = iter(["collides", "recovered"])

    monkeypatch.setattr(
        "app.routes.generate_short_code",
        lambda *args, **kwargs: next(codes),
    )

    response = client.post(
        "/api/v1/links",
        json={"original_url": "https://example.org"},
    )

    assert response.status_code == 201, response.text
    assert response.json()["short_code"] == "recovered"


def test_create_short_link_fails_cleanly_when_codes_are_exhausted(client, monkeypatch):
    first = client.post(
        "/api/v1/links",
        json={"original_url": "https://example.com", "alias": "always"},
    )

    assert first.status_code == 201, first.text

    monkeypatch.setattr(
        "app.routes.generate_short_code",
        lambda *args, **kwargs: "always",
    )

    response = client.post(
        "/api/v1/links",
        json={"original_url": "https://example.org"},
    )

    assert response.status_code == 503, response.text


def test_concurrent_alias_claim_has_exactly_one_winner(test_engine, signing_key):
    """Two simultaneous claims of the same alias must not both succeed."""
    import threading

    from fastapi.testclient import TestClient
    from sqlalchemy import text
    from sqlalchemy.orm import Session

    from app.database import get_db
    from app.main import app

    from conftest import make_token

    token = make_token(signing_key)

    def override_get_db():
        session = Session(test_engine)

        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db

    statuses: list[int] = []
    barrier = threading.Barrier(2)

    def claim() -> None:
        with TestClient(
            app, headers={"Authorization": f"Bearer {token}"}
        ) as test_client:
            barrier.wait(timeout=10)
            response = test_client.post(
                "/api/v1/links",
                json={"original_url": "https://example.com", "alias": "raceclaim"},
            )
            statuses.append(response.status_code)

    threads = [threading.Thread(target=claim) for _ in range(2)]

    try:
        for thread in threads:
            thread.start()

        for thread in threads:
            thread.join(timeout=30)
    finally:
        app.dependency_overrides.pop(get_db, None)

        with test_engine.begin() as connection:
            connection.execute(
                text("DELETE FROM short_links WHERE short_code = 'raceclaim'")
            )

    assert sorted(statuses) == [201, 409], statuses
