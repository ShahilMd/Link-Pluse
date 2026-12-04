from types import SimpleNamespace

from fastapi.testclient import TestClient
from sqlalchemy import select, func
from sqlalchemy.exc import OperationalError

from app.database import get_db
from app.main import app
from app.models import ClickEvents, ShortLink


def test_short_link_redirects_to_original_url(client, test_connection):
    destination = "https://vercel.com"
    expected_url = "https://vercel.com/"


    short_link = client.post(
        "/api/v1/links",
        json={"original_url": destination}
    )

    assert short_link.status_code == 201, short_link.text

    link = short_link.json() 

    redirect_response = client.get(
        f"/{link["short_code"]}",
        follow_redirects=False
    )

    assert redirect_response.status_code == 302, redirect_response.text
    assert redirect_response.headers["location"] == expected_url




def test_redirect_records_one_click(client, test_connection):
    destination = "https://google.com"

    short_Link = client.post(
        "api/v1/links",
        json={"original_url": destination}
    )

    assert short_Link.status_code == 201, short_Link.text

    generated_link_response = short_Link.json()

    count_statment = select(
        func.count()
    ).select_from(
        ClickEvents
    ).where(
        generated_link_response["id"] ==ClickEvents.short_link_id 
    )

    count_before = test_connection.execute(count_statment).scalar() or 0

    assert count_before == 0, "Click events should be 0 before redirect"

    redirect = client.get(
        f"/{generated_link_response["short_code"]}",
        follow_redirects=False
    )


    assert redirect.status_code == 302, redirect.text

    count_after = test_connection.execute(count_statment).scalar() or 0

    assert count_after == count_before + 1, "Click events should be 1 after redirect"




def test_unknown_short_code(client, test_connection):
    short_code = "fsjbfjk"

    code_exist = test_connection.execute(
        select(
            ShortLink.id
        )
        .where(
            ShortLink.short_code == short_code
        )).scalar_one_or_none()

    assert code_exist is None

    count_statment = select(
        func.count()
    ).select_from(ClickEvents)

    count_before = test_connection.execute(count_statment).scalar_one()

    result = client.get(
        f"/{short_code}",
        follow_redirects=False,
    )

    assert result.status_code == 404, result.text
    assert "location" not in result.headers
    assert result.json()["detail"] == "Short link not found"


    count_after = test_connection.execute(count_statment).scalar_one()

    assert count_before == count_after


def test_head_request_is_not_counted_as_a_click(client, test_connection):
    """HEAD describes a redirect without following it, so it is not a click."""
    created = client.post(
        "/api/v1/links",
        json={"original_url": "https://example.com"},
    )

    assert created.status_code == 201, created.text

    link_id = created.json()["id"]

    count_statment = select(
        func.count()
    ).select_from(ClickEvents).where(ClickEvents.short_link_id == link_id)

    count_before = test_connection.execute(count_statment).scalar_one()

    head_response = client.head(
        f"/{created.json()["short_code"]}",
        follow_redirects=False,
    )

    assert head_response.status_code == 302, head_response.text
    assert head_response.headers["location"] == "https://example.com/"

    count_after = test_connection.execute(count_statment).scalar_one()

    assert count_after == count_before, "HEAD requests must not be counted"


def test_referrer_is_stored_as_hostname_only(client, test_connection):
    """Only the referrer hostname is persisted (PRD NFR-01)."""
    created = client.post(
        "/api/v1/links",
        json={"original_url": "https://example.com"},
    )

    assert created.status_code == 201, created.text

    link_id = created.json()["id"]

    client.get(
        f"/{created.json()["short_code"]}",
        follow_redirects=False,
        headers={"referer": "https://www.instagram.com/p/abc123/?utm_source=share"},
    )

    stored = test_connection.execute(
        select(ClickEvents.referrer_host).where(ClickEvents.short_link_id == link_id)
    ).scalar_one()

    assert stored == "www.instagram.com"


def test_redirect_still_works_when_analytics_write_fails():
    """A failed analytics write must never block an already resolved redirect."""
    link = SimpleNamespace(
        id=1,
        short_code="somecode",
        original_url="https://example.com/",
        deep_link_enabled=True,
        og_title=None,
        og_description=None,
        og_image=None,
        campaign_id=None,
    )

    class FailingCommitSession:
        def __init__(self):
            self.rolled_back = False
            self.events = []

        def scalar(self, statement):
            return link

        def add(self, event):
            self.events.append(event)

        def commit(self):
            raise OperationalError("INSERT INTO click_events", {}, Exception("disk full"))

        def rollback(self):
            self.rolled_back = True

    session = FailingCommitSession()

    def override_get_db():
        yield session

    app.dependency_overrides[get_db] = override_get_db

    try:
        with TestClient(app) as test_client:
            response = test_client.get("/somecode", follow_redirects=False)
    finally:
        app.dependency_overrides.pop(get_db, None)

    assert response.status_code == 302, response.text
    assert response.headers["location"] == "https://example.com/"
    assert session.rolled_back is True
    assert len(session.events) == 1


def test_redirect_returns_503_when_lookup_fails():
    """A failed lookup cannot resolve a destination, so it is a controlled 503."""
    class BrokenSession:
        def scalar(self, statement):
            raise OperationalError("SELECT short_links", {}, Exception("database down"))

        def rollback(self):
            pass

    def override_get_db():
        yield BrokenSession()

    app.dependency_overrides[get_db] = override_get_db

    try:
        with TestClient(app) as test_client:
            response = test_client.get("/somecode", follow_redirects=False)
    finally:
        app.dependency_overrides.pop(get_db, None)

    assert response.status_code == 503, response.text
    assert response.json()["detail"] == "This link is temporarily unavailable."
