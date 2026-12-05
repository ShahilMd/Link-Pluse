"""Campaign grouping: create, list, rename, delete (FR-07, API_SPEC 4)."""


def _create(client, name="Spring launch"):
    response = client.post("/api/v1/campaigns", json={"name": name})
    assert response.status_code == 201, response.text
    return response.json()


def test_create_returns_the_campaign(client):
    created = _create(client, "Spring launch")

    assert created["name"] == "Spring launch"
    assert isinstance(created["id"], int)
    assert created["created_at"]


def test_a_duplicate_name_for_the_same_owner_conflicts(client):
    _create(client, "Launch")

    duplicate = client.post("/api/v1/campaigns", json={"name": "Launch"})

    assert duplicate.status_code == 409, duplicate.text
    assert duplicate.json()["detail"] == "You already have a campaign with that name."


def test_the_same_name_is_allowed_for_another_creator(client_factory):
    first = client_factory(user_id="camp-a", email="camp-a@links.test")
    second = client_factory(user_id="camp-b", email="camp-b@links.test")

    assert _create(first, "Shared name")["name"] == "Shared name"
    assert _create(second, "Shared name")["name"] == "Shared name"


def test_list_shows_only_your_own_campaigns(client_factory):
    first = client_factory(user_id="camp-list-1", email="list-1@links.test")
    second = client_factory(user_id="camp-list-2", email="list-2@links.test")

    mine = _create(first, "Mine")
    _create(second, "Theirs")

    listed = first.get("/api/v1/campaigns")

    assert listed.status_code == 200, listed.text
    names = {item["name"] for item in listed.json()}

    assert names == {"Mine"}
    assert mine["id"] in {item["id"] for item in listed.json()}


def test_rename_updates_the_name(client):
    created = _create(client, "Old name")

    renamed = client.patch(
        f"/api/v1/campaigns/{created['id']}", json={"name": "New name"}
    )

    assert renamed.status_code == 200, renamed.text
    assert renamed.json()["name"] == "New name"
    assert renamed.json()["id"] == created["id"]


def test_rename_onto_an_existing_name_conflicts(client):
    _create(client, "Taken")
    other = _create(client, "Free")

    conflict = client.patch(
        f"/api/v1/campaigns/{other['id']}", json={"name": "Taken"}
    )

    assert conflict.status_code == 409, conflict.text


def test_a_blank_or_oversized_name_is_rejected(client):
    blank = client.post("/api/v1/campaigns", json={"name": "   "})
    assert blank.status_code == 422, blank.text

    oversized = client.post(
        "/api/v1/campaigns", json={"name": "x" * 81}
    )
    assert oversized.status_code == 422, oversized.text


def test_another_creator_cannot_touch_a_campaign(client_factory):
    first = client_factory(user_id="camp-own-1", email="own-1@links.test")
    second = client_factory(user_id="camp-own-2", email="own-2@links.test")

    created = _create(first, "Private")

    # There is no single-campaign read route: GET answers 405 for everyone.
    assert second.get(f"/api/v1/campaigns/{created['id']}").status_code == 405
    assert (
        second.patch(
            f"/api/v1/campaigns/{created['id']}", json={"name": "Stolen"}
        ).status_code
        == 404
    )
    assert second.delete(f"/api/v1/campaigns/{created['id']}").status_code == 404

    still_there = first.get("/api/v1/campaigns").json()
    assert {item["name"] for item in still_there} == {"Private"}


def test_deleting_a_campaign_ungroups_its_links_without_deleting_them(client):
    campaign = _create(client, "Disband")
    link = client.post(
        "/api/v1/links",
        json={
            "original_url": "https://example.com",
            "campaign_id": campaign["id"],
        },
    )
    assert link.status_code == 201, link.text
    link_id = link.json()["id"]

    deleted = client.delete(f"/api/v1/campaigns/{campaign['id']}")

    assert deleted.status_code == 204, deleted.text

    # The link survives, active and ungrouped (FR-07).
    stored = client.get(f"/api/v1/links/{link_id}")
    assert stored.status_code == 200, stored.text
    assert stored.json()["campaign_id"] is None
    assert stored.json()["status"] == "active"

    # The campaign is gone; a second delete is a 404.
    assert client.get("/api/v1/campaigns").json() == []
    assert client.delete(f"/api/v1/campaigns/{campaign['id']}").status_code == 404


def test_an_unauthenticated_caller_gets_no_campaign_routes(anonymous_client):
    assert anonymous_client.get("/api/v1/campaigns").status_code == 401
    assert (
        anonymous_client.post(
            "/api/v1/campaigns", json={"name": "Sneaky"}
        ).status_code
        == 401
    )


def test_an_unverified_account_cannot_write_campaigns(client_factory):
    """Campaign writes join the verified-creator workflow (FR-01)."""
    unverified = client_factory(
        user_id="unverified-campaign",
        email="unverified-campaign@links.test",
        email_verified=False,
    )

    response = unverified.post("/api/v1/campaigns", json={"name": "Unverified"})

    assert response.status_code == 403, response.text
    assert unverified.get("/api/v1/campaigns").json() == []


def _create_link(client):
    result = client.post("/api/v1/links", json={"original_url": "https://example.com"})
    assert result.status_code == 201, result.text
    return result.json()["id"]


def _link_campaign(client, id_):
    return client.get(f"/api/v1/links/{id_}").json()["campaign_id"]


def test_campaign_create_and_bulk_update_membership(client):
    first, second = _create_link(client), _create_link(client)
    created = client.post("/api/v1/campaigns", json={
        "name": "With links", "add_link_ids": [first],
    })
    assert created.status_code == 201, created.text
    campaign_id = created.json()["id"]
    assert _link_campaign(client, first) == campaign_id

    updated = client.patch(f"/api/v1/campaigns/{campaign_id}", json={
        "name": "Changed", "add_link_ids": [second], "remove_link_ids": [first],
    })
    assert updated.status_code == 200, updated.text
    assert updated.json()["name"] == "Changed"
    assert _link_campaign(client, first) is None
    assert _link_campaign(client, second) == campaign_id


def test_foreign_membership_rolls_back_campaign_creation_and_rename(client_factory):
    owner = client_factory(user_id="campaign-owner", email="campaign-owner@links.test")
    foreign = client_factory(user_id="campaign-foreign", email="campaign-foreign@links.test")
    own_id, foreign_id = _create_link(owner), _create_link(foreign)
    invalid = {"name": "Invalid", "add_link_ids": [own_id, foreign_id]}
    created = owner.post("/api/v1/campaigns", json=invalid)
    assert created.status_code == 404, created.text
    assert owner.get("/api/v1/campaigns").json() == []

    campaign = _create(owner, "Original")
    changed = owner.patch(f"/api/v1/campaigns/{campaign['id']}", json=invalid)
    assert changed.status_code == 404, changed.text
    assert owner.get("/api/v1/campaigns").json() == [campaign]
    assert _link_campaign(owner, own_id) is None
    assert _link_campaign(foreign, foreign_id) is None


def test_stale_campaign_removal_rolls_back_name_and_additions(client):
    first, second = _create_link(client), _create_link(client)
    campaign = _create(client, "Original")
    changed = client.patch(f"/api/v1/campaigns/{campaign['id']}", json={
        "name": "Changed", "add_link_ids": [first], "remove_link_ids": [second],
    })
    assert changed.status_code == 409, changed.text
    assert client.get("/api/v1/campaigns").json() == [campaign]
    assert _link_campaign(client, first) is None
