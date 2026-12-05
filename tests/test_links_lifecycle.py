"""Link lifecycle: title and campaign on create, edit, disable, delete.

Covers FR-05 (manage links) and the assignment half of FR-07. Campaign
 CRUD itself lives in tests/test_campaigns.py.
"""

from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from fastapi import HTTPException
from sqlalchemy import delete, func, insert, select, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.auth.tokens import AuthenticatedUser
from app.models import Campaign, ClickEvents, ShortLink, User
from app.routes import _editable_link_or_404, delete_short_link


def _create(client, **body):
    response = client.post(
        "/api/v1/links",
        json={"original_url": "https://example.com", **body},
    )

    assert response.status_code == 201, response.text
    return response.json()


def _owner_uuid(test_connection, auth_user_id: str):
    return test_connection.execute(
        select(User.id).where(User.auth_user_id == auth_user_id)
    ).scalar_one()


def _ensure_user(client) -> None:
    """Materialize the account row on the first authenticated request."""
    response = client.get("/api/v1/links/me")
    assert response.status_code == 200, response.text


def _raw_campaign(test_connection, owner_id, name: str) -> int:
    """Insert a campaign directly; the CRUD API is not under test here."""
    return test_connection.execute(
        insert(Campaign)
        .values(owner_id=owner_id, name=name)
        .returning(Campaign.id)
    ).scalar_one()


def test_create_carries_title_campaign_and_full_link_out(client, test_connection):
    """POST /links answers the documented LinkOut contract (API_SPEC 3)."""
    _ensure_user(client)
    campaign_id = _raw_campaign(
        test_connection, _owner_uuid(test_connection, "auth-user-1"), "Spring"
    )

    created = _create(
        client,
        title="Launch tweet",
        campaign_id=campaign_id,
        alias="launch",
    )

    assert created["title"] == "Launch tweet"
    assert created["campaign_id"] == campaign_id
    assert created["status"] == "active"
    assert created["short_code"] == "launch"
    assert created["short_url"] == "https://links.test/launch"
    assert created["total_clicks_30d"] == 0
    assert created["updated_at"]
    assert created["created_at"]


def test_create_rejects_an_unknown_campaign(client):
    response = client.post(
        "/api/v1/links",
        json={"original_url": "https://example.com", "campaign_id": 999_999},
    )

    assert response.status_code == 404, response.text


def test_create_rejects_another_creators_campaign(client_factory, test_connection):
    first = client_factory(user_id="creator-a", email="a@links.test")
    second = client_factory(user_id="creator-b", email="b@links.test")

    # Materialize both account rows, then build a campaign for A.
    assert first.get("/api/v1/links/me").status_code == 200
    assert second.get("/api/v1/links/me").status_code == 200

    campaign_id = _raw_campaign(
        test_connection, _owner_uuid(test_connection, "creator-a"), "A only"
    )

    response = second.post(
        "/api/v1/links",
        json={"original_url": "https://example.com", "campaign_id": campaign_id},
    )

    assert response.status_code == 404, response.text


def test_patch_edits_fields_and_omitted_fields_keep_their_value(client, test_connection):
    _ensure_user(client)
    campaign_id = _raw_campaign(
        test_connection, _owner_uuid(test_connection, "auth-user-1"), "Patch run"
    )
    created = _create(client, title="Old title", og_title="Preview")

    patched = client.patch(
        f"/api/v1/links/{created['id']}",
        json={"title": "New title", "campaign_id": campaign_id},
    )

    assert patched.status_code == 200, patched.text
    body = patched.json()
    assert body["title"] == "New title"
    assert body["campaign_id"] == campaign_id
    # Omitted fields keep their stored value (D-24 semantics).
    assert body["og_title"] == "Preview"
    assert body["original_url"] == created["original_url"]
    assert body["short_code"] == created["short_code"]


def test_patch_can_clear_nullable_fields(client):
    created = _create(client, title="Doomed", og_title="Preview")

    cleared = client.patch(f"/api/v1/links/{created['id']}", json={"title": None})

    assert cleared.status_code == 200, cleared.text
    assert cleared.json()["title"] is None

    cleared_again = client.patch(
        f"/api/v1/links/{created['id']}",
        json={"campaign_id": None, "og_title": None},
    )

    assert cleared_again.status_code == 200, cleared_again.text
    assert cleared_again.json()["campaign_id"] is None
    assert cleared_again.json()["og_title"] is None


def test_an_invalid_patch_changes_nothing(client):
    created = _create(client, title="Keep me", original_url="https://example.com")

    bad_destination = client.patch(
        f"/api/v1/links/{created['id']}",
        json={"title": "Should not land", "original_url": "http://127.0.0.1/x"},
    )

    assert bad_destination.status_code == 422, bad_destination.text

    unchangeable = client.patch(
        f"/api/v1/links/{created['id']}",
        json={"original_url": None},
    )

    assert unchangeable.status_code == 422, unchangeable.text

    stored = client.get(f"/api/v1/links/{created['id']}").json()
    assert stored["title"] == "Keep me"
    assert stored["original_url"] == "https://example.com/"


def test_deactivated_and_deleted_links_serve_a_generic_404_with_no_event(
    client, test_connection
):
    created = _create(client, alias="gatekept")
    code = created["short_code"]
    link_id = created["id"]

    def event_count() -> int:
        return test_connection.execute(
            select(func.count())
            .select_from(ClickEvents)
            .where(ClickEvents.short_link_id == link_id)
        ).scalar_one()

    assert client.get(f"/{code}", follow_redirects=False).status_code == 302
    assert event_count() == 1

    deactivated = client.post(f"/api/v1/links/{link_id}/deactivate")

    assert deactivated.status_code == 200, deactivated.text
    assert deactivated.json()["status"] == "disabled"

    missing = client.get(f"/{code}", follow_redirects=False)

    assert missing.status_code == 404
    assert missing.json()["detail"] == "Short link not found"

    # The tap on a dead link created no event (FR-05).
    assert event_count() == 1

    # A funnel beacon for an inactive link records nothing either.
    beacon = client.post(
        "/api/v1/events/beacon", json={"code": code, "action": "interstitial_tap"}
    )
    assert beacon.status_code == 204, beacon.text
    assert event_count() == 1

    reactivated = client.post(f"/api/v1/links/{link_id}/activate")

    assert reactivated.status_code == 200, reactivated.text
    assert reactivated.json()["status"] == "active"
    assert client.get(f"/{code}", follow_redirects=False).status_code == 302
    assert event_count() == 2


def test_delete_hides_the_link_nulls_bio_blocks_and_stays_readable(client):
    claimed = client.put("/api/v1/bio/profile", json={"username": "lifecycle"})
    assert claimed.status_code == 201, claimed.text

    created = _create(client, alias="goodbye")
    block = client.post(
        "/api/v1/bio/blocks",
        json={"type": "smart_link_ref", "short_link_id": created["id"]},
    )
    assert block.status_code == 201, block.text

    deleted = client.delete(f"/api/v1/links/{created['id']}")

    assert deleted.status_code == 204, deleted.text

    # The public path answers the generic 404 and records nothing.
    assert (
        client.get(f"/{created['short_code']}", follow_redirects=False).status_code
        == 404
    )

    # The management read still sees the row, honestly labeled.
    stored = client.get(f"/api/v1/links/{created['id']}")
    assert stored.status_code == 200, stored.text
    assert stored.json()["status"] == "deleted"

    # A page never renders a dead button: the reference is nulled and the
    # database trigger hides the block.
    page = client.get("/api/v1/bio/profile").json()["blocks"][0]
    assert page["short_link_id"] is None
    assert page["is_visible"] is False

    # A deleted link is gone from the write surface.
    assert client.delete(f"/api/v1/links/{created['id']}").status_code == 404
    assert (
        client.patch(
            f"/api/v1/links/{created['id']}", json={"title": "Zombie"}
        ).status_code
        == 404
    )
    assert (
        client.post(f"/api/v1/links/{created['id']}/activate").status_code == 404
    )


    assert client.post(
        "/api/v1/bio/blocks",
        json={"type": "smart_link_ref", "short_link_id": created["id"]},
    ).status_code == 404


def test_public_bio_hides_disabled_link_until_reactivated(client):
    claimed = client.put(
        "/api/v1/bio/profile", json={"username": "link_state", "status": "published"}
    )
    assert claimed.status_code == 201, claimed.text
    link = _create(client)
    block = client.post(
        "/api/v1/bio/blocks",
        json={"type": "smart_link_ref", "short_link_id": link["id"]},
    )
    assert block.status_code == 201, block.text

    def public_block_ids():
        page = client.get("/api/v1/public/bio/link_state")
        assert page.status_code == 200, page.text
        return [item["id"] for item in page.json()["blocks"]]

    assert public_block_ids() == [block.json()["id"]]
    assert client.post(f"/api/v1/links/{link['id']}/deactivate").status_code == 200
    assert public_block_ids() == []
    assert client.post(f"/api/v1/links/{link['id']}/activate").status_code == 200
    assert public_block_ids() == [block.json()["id"]]


def test_link_writers_wait_for_delete_and_recheck_status(test_engine):
    owner_id = uuid4()
    owner = AuthenticatedUser(
        id=str(owner_id), email="lifecycle-race@links.test", email_verified=True,
    )
    with test_engine.begin() as connection:
        connection.execute(insert(User).values(
            id=owner_id, auth_user_id=str(owner_id), email=owner.email,
        ))
        link_id = connection.scalar(
            insert(ShortLink).values(
                owner_id=owner_id, original_url="https://example.com",
                short_code="liferace", status="disabled",
            ).returning(ShortLink.id)
        )

    try:
        with (
            test_engine.begin() as transaction,
            Session(transaction, join_transaction_mode="create_savepoint") as deleting,
            Session(test_engine) as activating,
        ):
            assert delete_short_link(link_id, deleting, owner).status_code == 204
            activating.execute(text("SET LOCAL lock_timeout = '100ms'"))
            with pytest.raises(OperationalError) as error:
                _editable_link_or_404(activating, link_id, owner.id)
            assert error.value.orig.sqlstate == "55P03"
            activating.rollback()

        with Session(test_engine) as activating:
            with pytest.raises(HTTPException) as error:
                _editable_link_or_404(activating, link_id, owner.id)
            assert error.value.status_code == 404
    finally:
        with test_engine.begin() as connection:
            connection.execute(delete(User).where(User.id == owner_id))


def test_list_filters_by_status_campaign_and_search(client, test_connection):
    _ensure_user(client)
    owner = _owner_uuid(test_connection, "auth-user-1")
    campaign_a = _raw_campaign(test_connection, owner, "Filter A")
    campaign_b = _raw_campaign(test_connection, owner, "Filter B")

    in_a = _create(client, title="Alpha announcement", campaign_id=campaign_a)
    in_b = _create(client, title="Beta announcement", campaign_id=campaign_b)
    ungrouped = _create(client, title="Loose end")
    disabled = _create(client, title="Paused offer")
    removed = _create(client, title="Retired offer")

    client.post(f"/api/v1/links/{disabled['id']}/deactivate")
    assert client.delete(f"/api/v1/links/{removed['id']}").status_code == 204

    def ids(params=""):
        response = client.get(f"/api/v1/links{params}")
        assert response.status_code == 200, response.text
        return {item["id"] for item in response.json()["items"]}

    # Deleted links are hidden unless asked for.
    default_ids = ids()
    assert removed["id"] not in default_ids
    assert {in_a["id"], in_b["id"], ungrouped["id"], disabled["id"]} <= default_ids

    assert ids("?status=disabled") == {disabled["id"]}
    assert ids("?status=deleted") == {removed["id"]}
    assert ids(f"?campaign_id={campaign_a}") == {in_a["id"]}
    assert ids("?campaign_id=999999") == set()

    bad_status = client.get("/api/v1/links?status=nope")
    assert bad_status.status_code == 422, bad_status.text

    # q finds by title, by code and by destination (FR-05).
    assert ids("?q=announcement") == {in_a["id"], in_b["id"]}
    assert ids(f"?q={ungrouped['short_code']}") == {ungrouped["id"]}


def test_another_creator_cannot_touch_a_link(client_factory):
    first = client_factory(user_id="owner-1", email="one@links.test")
    second = client_factory(user_id="owner-2", email="two@links.test")

    created = first.post(
        "/api/v1/links", json={"original_url": "https://example.com"}
    )
    assert created.status_code == 201, created.text
    link_id = created.json()["id"]

    assert second.get(f"/api/v1/links/{link_id}").status_code == 404
    assert (
        second.patch(
            f"/api/v1/links/{link_id}", json={"title": "Stolen"}
        ).status_code
        == 404
    )
    assert second.post(f"/api/v1/links/{link_id}/deactivate").status_code == 404
    assert second.post(f"/api/v1/links/{link_id}/activate").status_code == 404
    assert second.delete(f"/api/v1/links/{link_id}").status_code == 404


def test_total_clicks_30d_counts_humans_only(client, test_connection):
    created = _create(client, alias="counted")
    link_id = created["id"]
    code = created["short_code"]

    # One ordinary tap (python-httpx is not a bot signature).
    assert client.get(f"/{code}", follow_redirects=False).status_code == 302

    # A crawler tap is recorded but excluded from headline numbers.
    assert (
        client.get(
            f"/{code}",
            follow_redirects=False,
            headers={"user-agent": "Mozilla/5.0 (compatible; Googlebot/2.1)"},
        ).status_code
        == 200
    )

    # An interstitial funnel signal is not a click (ANALYTICS_SPEC 2.1).
    assert (
        client.post(
            "/api/v1/events/beacon",
            json={"code": code, "action": "interstitial_tap"},
        ).status_code
        == 204
    )

    # An event outside the 30-day window does not count.
    test_connection.execute(
        insert(ClickEvents).values(
            short_link_id=link_id,
            clicked_at=datetime.now(timezone.utc) - timedelta(days=31),
            is_bot=False,
            deep_link_action="none",
        )
    )

    stored = client.get(f"/api/v1/links/{link_id}").json()

    assert stored["total_clicks_30d"] == 1
