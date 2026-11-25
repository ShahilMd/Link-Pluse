"""The bio page blocks API: create, edit, reorder and delete page blocks."""

import pytest
from sqlalchemy import select

from app.models import BioBlock


def _claim(client, username="shahil"):
    response = client.put(
        "/api/v1/bio/profile",
        json={"username": username},
    )

    assert response.status_code == 201, response.text


def _add(client, **body):
    return client.post("/api/v1/bio/blocks", json=body)


def _link(client, title="My site", url="https://example.com", **extra):
    return _add(client, type="link", title=title, url=url, **extra)


def _page(client):
    response = client.get("/api/v1/bio/profile")

    assert response.status_code == 200, response.text

    return response.json()


def test_a_link_block_is_appended_with_a_dense_order(client):
    _claim(client)

    response = _link(client)

    assert response.status_code == 201, response.text

    block = response.json()

    assert block["type"] == "link"
    assert block["title"] == "My site"
    assert block["url"] == "https://example.com"
    assert block["payload"] == {"style": "normal"}
    assert block["sort_order"] == 0
    assert block["is_visible"] is True

    second = _link(client, title="Second", url="https://example.org").json()

    assert second["sort_order"] == 1

    blocks = _page(client)["blocks"]

    assert [item["title"] for item in blocks] == ["My site", "Second"]


def test_a_page_must_be_claimed_before_blocks_exist(client):
    assert _link(client).status_code == 404


@pytest.mark.parametrize(
    "body",
    [
        {"type": "link", "url": "https://example.com"},
        {"type": "link", "title": "No destination"},
        {"type": "unknown_type"},
        {"type": "link", "title": "T", "url": "https://example.com", "payload": {"style": "loud"}},
        {"type": "link", "title": "T", "url": "https://example.com", "payload": {"colour": "red"}},
        {"type": "header", "payload": {}},
        {"type": "text", "payload": {"text": "x" * 301}},
        {"type": "image", "payload": {"image_url": "https://example.com/a.png"}},
        {"type": "video_embed", "payload": {"provider": "vimeo", "video_url": "https://example.com/v"}},
        {"type": "divider", "payload": {"stray": True}},
    ],
)
def test_an_invalid_block_is_rejected(client, body):
    _claim(client)

    response = _add(client, **body)

    assert response.status_code == 422, response.text
    assert _page(client)["blocks"] == []


@pytest.mark.parametrize(
    "url",
    [
        "javascript:alert(1)",
        "http://127.0.0.1/secret",
        "http://localhost/x",
        "https://user:pass@example.com/x",
        "https://links.test/loop",
        "ftp://example.com/file",
    ],
)
def test_a_block_url_obeys_the_link_policy(client, url):
    _claim(client)

    response = _link(client, url=url)

    assert response.status_code == 422, response.text


def test_an_image_block_validates_every_url(client):
    _claim(client)

    ok = _add(
        client,
        type="image",
        payload={
            "image_url": "https://example.com/cover.png",
            "alt": "A cover image",
            "link_url": "https://example.com",
        },
    )

    assert ok.status_code == 201, ok.text
    assert ok.json()["payload"]["alt"] == "A cover image"

    unsafe = _add(
        client,
        type="image",
        payload={
            "image_url": "javascript:alert(1)",
            "alt": "A cover image",
        },
    )

    assert unsafe.status_code == 422, unsafe.text


def test_a_video_block_keeps_its_provider(client):
    _claim(client)

    response = _add(
        client,
        type="video_embed",
        payload={
            "provider": "youtube",
            "video_url": "https://www.youtube.com/watch?v=abc",
        },
    )

    assert response.status_code == 201, response.text
    assert response.json()["payload"] == {
        "provider": "youtube",
        "video_url": "https://www.youtube.com/watch?v=abc",
    }


def test_a_creator_can_reference_their_own_smart_link(client):
    _claim(client)

    link = client.post(
        "/api/v1/links",
        json={"original_url": "https://example.com", "alias": "smart-link"},
    )

    assert link.status_code == 201, link.text

    response = _add(
        client,
        type="smart_link_ref",
        short_link_id=link.json()["id"],
    )

    assert response.status_code == 201, response.text
    assert response.json()["short_link_id"] == link.json()["id"]
    assert response.json()["url"] is None


def test_a_smart_link_block_needs_the_reference(client):
    _claim(client)

    assert _add(client, type="smart_link_ref").status_code == 422
    assert _add(client, type="smart_link_ref", short_link_id=999_999).status_code == 404


def test_another_creators_smart_link_cannot_be_referenced(client_factory):
    first = client_factory(user_id="creator-one", email="one@links.test")
    second = client_factory(user_id="creator-two", email="two@links.test")

    _claim(first)
    _claim(second, "second_page")

    theirs = first.post(
        "/api/v1/links",
        json={"original_url": "https://example.com", "alias": "their-smart"},
    ).json()

    response = _add(second, type="smart_link_ref", short_link_id=theirs["id"])

    # A valid id is not authorization: the answer does not disclose that
    # the link exists.
    assert response.status_code == 404, response.text


def test_the_social_row_can_be_placed_once(client):
    _claim(client)

    first = _add(client, type="social_icons")

    assert first.status_code == 201, first.text

    second = _add(client, type="social_icons")

    assert second.status_code == 409, second.text


def test_the_social_row_guard_is_also_a_database_invariant(client, test_connection):
    """Two concurrent creates cannot both place a social row."""
    _claim(client)

    assert _add(client, type="social_icons").status_code == 201

    from sqlalchemy.exc import IntegrityError

    from app.models import BioProfile

    profile_id = test_connection.execute(
        select(BioProfile.id)
    ).scalar_one()

    with pytest.raises(IntegrityError):
        test_connection.execute(
            BioBlock.__table__.insert().values(
                profile_id=profile_id,
                type="social_icons",
                sort_order=99,
                payload={},
                is_visible=True,
            )
        )


def test_a_page_cannot_hold_more_than_fifty_blocks(client):
    _claim(client)

    for index in range(50):
        assert _link(
            client,
            title=f"Block {index}",
            url=f"https://example.com/{index}",
        ).status_code == 201

    response = _link(client, title="One too many")

    assert response.status_code == 422, response.text
    assert len(_page(client)["blocks"]) == 50


def test_a_block_can_be_edited(client, test_connection):
    _claim(client)

    block = _link(client).json()

    response = client.patch(
        f"/api/v1/bio/blocks/{block['id']}",
        json={"title": "Renamed", "is_visible": False},
    )

    assert response.status_code == 200, response.text

    body = response.json()

    assert body["title"] == "Renamed"
    assert body["is_visible"] is False
    # The destination was not touched.
    assert body["url"] == "https://example.com"

    stored = test_connection.execute(
        select(BioBlock.title, BioBlock.is_visible).where(
            BioBlock.id == block["id"]
        )
    ).one()

    assert stored.title == "Renamed"
    assert stored.is_visible is False


def test_changing_the_type_clears_fields_the_new_type_does_not_use(client):
    _claim(client)

    block = _link(client).json()

    response = client.patch(
        f"/api/v1/bio/blocks/{block['id']}",
        json={"type": "divider"},
    )

    assert response.status_code == 200, response.text

    body = response.json()

    assert body["type"] == "divider"
    assert body["title"] is None
    assert body["url"] is None
    assert body["payload"] == {}

    # Turning it back into a link needs a label and a destination again.
    assert client.patch(
        f"/api/v1/bio/blocks/{block['id']}",
        json={"type": "link"},
    ).status_code == 422


def test_a_type_change_cannot_add_a_second_social_row(client):
    _claim(client)

    _add(client, type="social_icons")
    divider = _add(client, type="divider").json()

    response = client.patch(
        f"/api/v1/bio/blocks/{divider['id']}",
        json={"type": "social_icons"},
    )

    assert response.status_code == 409, response.text


def test_an_unknown_block_is_not_editable(client):
    _claim(client)

    assert client.patch(
        "/api/v1/bio/blocks/999999",
        json={"title": "Nope"},
    ).status_code == 404


def test_another_creators_block_is_not_reachable(client_factory):
    first = client_factory(user_id="creator-one", email="one@links.test")
    second = client_factory(user_id="creator-two", email="two@links.test")

    _claim(first)
    _claim(second, "second_page")

    theirs = _link(first).json()

    assert second.patch(
        f"/api/v1/bio/blocks/{theirs['id']}",
        json={"title": "Mine now"},
    ).status_code == 404

    assert second.delete(f"/api/v1/bio/blocks/{theirs['id']}").status_code == 404


def test_deleting_a_block_closes_the_gap(client):
    _claim(client)

    first = _link(client, title="First", url="https://example.com/1").json()
    second = _link(client, title="Second", url="https://example.com/2").json()
    third = _link(client, title="Third", url="https://example.com/3").json()

    response = client.delete(f"/api/v1/bio/blocks/{second['id']}")

    assert response.status_code == 204, response.text

    blocks = _page(client)["blocks"]

    assert [block["id"] for block in blocks] == [first["id"], third["id"]]
    assert [block["sort_order"] for block in blocks] == [0, 1]


def test_reordering_rewrites_the_whole_page(client):
    _claim(client)

    ids = [
        _link(client, title=f"Block {index}", url=f"https://example.com/{index}").json()["id"]
        for index in range(4)
    ]

    response = client.post(
        "/api/v1/bio/blocks/reorder",
        json={"ordered_ids": list(reversed(ids))},
    )

    assert response.status_code == 204, response.text

    blocks = _page(client)["blocks"]

    assert [block["id"] for block in blocks] == list(reversed(ids))
    assert [block["sort_order"] for block in blocks] == [0, 1, 2, 3]


def test_an_incomplete_or_duplicated_order_is_rejected(client):
    _claim(client)

    ids = [
        _link(client, title=f"Block {index}", url=f"https://example.com/{index}").json()["id"]
        for index in range(3)
    ]

    cases = [
        [],
        ids[:2],
        [ids[0], ids[0], ids[1], ids[2]],
        [ids[0], ids[1], ids[2], ids[0]],
        [*ids, 999_999],
    ]

    for ordered_ids in cases:
        response = client.post(
            "/api/v1/bio/blocks/reorder",
            json={"ordered_ids": ordered_ids},
        )

        assert response.status_code == 422, (ordered_ids, response.text)

    # The page still holds the original order.
    assert [block["sort_order"] for block in _page(client)["blocks"]] == [0, 1, 2]


def test_a_new_block_is_appended_after_a_reorder(client):
    _claim(client)

    ids = [
        _link(client, title=f"Block {index}", url=f"https://example.com/{index}").json()["id"]
        for index in range(3)
    ]

    client.post(
        "/api/v1/bio/blocks/reorder",
        json={"ordered_ids": list(reversed(ids))},
    )

    appended = _link(client, title="New", url="https://example.com/new").json()

    assert appended["sort_order"] == 3


def test_deleting_a_referenced_smart_link_hides_the_block(client, test_connection):
    """A page must never offer a button whose destination was deleted."""
    from sqlalchemy import text

    _claim(client)

    link = client.post(
        "/api/v1/links",
        json={"original_url": "https://example.com", "alias": "vanishing"},
    ).json()

    block = _add(
        client,
        type="smart_link_ref",
        short_link_id=link["id"],
    ).json()

    test_connection.execute(
        text("DELETE FROM short_links WHERE id = :id"),
        {"id": link["id"]},
    )

    stored = _page(client)["blocks"][0]

    assert stored["id"] == block["id"]
    assert stored["short_link_id"] is None
    # The foreign key nulls the reference; the trigger hides the block.
    assert stored["is_visible"] is False


def test_concurrent_reorders_leave_a_dense_order(test_engine, signing_key):
    """Two interleaved reorders must not leave gaps or duplicates."""
    import threading

    from fastapi.testclient import TestClient
    from sqlalchemy import text
    from sqlalchemy.orm import Session

    from app.database import get_db
    from app.main import app

    from conftest import make_token

    token = make_token(
        signing_key,
        user_id="block-racer",
        email="block-racer@links.test",
    )

    def override_get_db():
        session = Session(test_engine)

        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db

    try:
        with TestClient(
            app, headers={"Authorization": f"Bearer {token}"}
        ) as setup:
            assert setup.put(
                "/api/v1/bio/profile",
                json={"username": "block_racer"},
            ).status_code == 201

            ids = [
                setup.post(
                    "/api/v1/bio/blocks",
                    json={
                        "type": "link",
                        "title": f"Block {index}",
                        "url": f"https://example.com/{index}",
                    },
                ).json()["id"]
                for index in range(4)
            ]

        statuses: list[int] = []
        barrier = threading.Barrier(2)

        def reorder(order: list[int]) -> None:
            with TestClient(
                app, headers={"Authorization": f"Bearer {token}"}
            ) as test_client:
                barrier.wait(timeout=10)
                response = test_client.post(
                    "/api/v1/bio/blocks/reorder",
                    json={"ordered_ids": order},
                )
                statuses.append(response.status_code)

        orders = [ids, list(reversed(ids))]
        threads = [
            threading.Thread(target=reorder, args=(order,)) for order in orders
        ]

        for thread in threads:
            thread.start()

        for thread in threads:
            thread.join(timeout=30)

        with Session(test_engine) as session:
            rows = session.execute(
                text(
                    "SELECT sort_order FROM bio_blocks "
                    "WHERE profile_id = ("
                    "  SELECT id FROM bio_profiles WHERE username = 'block_racer'"
                    ") ORDER BY sort_order"
                )
            ).scalars().all()
    finally:
        app.dependency_overrides.pop(get_db, None)

        with test_engine.begin() as connection:
            connection.execute(
                text("DELETE FROM bio_profiles WHERE username = 'block_racer'")
            )
            connection.execute(
                text("DELETE FROM users WHERE auth_user_id = 'block-racer'")
            )

    assert statuses == [204, 204], statuses
    # Dense: exactly one row per position, no gaps, no duplicates.
    assert rows == [0, 1, 2, 3], rows
