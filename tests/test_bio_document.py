def _header(text, **fields):
    return {"type": "header", "payload": {"text": text}, **fields}


def _save(client, version, profile, blocks):
    return client.put("/api/v1/bio/document", json={
        "version": version, "profile": profile, "blocks": blocks,
    })


def test_document_publishes_and_preserves_retained_block_ids(client):
    created = _save(client, None, {"username": "document", "status": "published"},
                    [_header("First"), _header("Second")])
    assert created.status_code == 201, created.text
    baseline = created.json()
    assert baseline["status"] == "published"
    first, second = baseline["blocks"]
    updated = _save(client, baseline["version"], {"display_name": "Creator"},
                    [_header("Edited", id=second["id"]), _header("New")])
    assert updated.status_code == 200, updated.text
    result = updated.json()
    assert result["version"] != baseline["version"]
    assert result["status"] == "published"
    assert result["blocks"][0]["id"] == second["id"]
    assert result["blocks"][1]["id"] not in {first["id"], second["id"]}
    assert client.get("/api/v1/bio/profile").json() == result


def test_document_validation_rolls_back_profile_and_removed_blocks(client):
    baseline = _save(client, None, {"username": "rollback"}, [_header("Keep")]).json()
    failed = _save(client, baseline["version"], {"status": "published"},
                   [_header("Valid first"), {"type": "link"}])
    assert failed.status_code == 422, failed.text
    assert client.get("/api/v1/bio/profile").json() == baseline


def test_document_conflicts_after_legacy_edit(client):
    baseline = _save(client, None, {"username": "conflict"}, [_header("Before")]).json()
    block_id = baseline["blocks"][0]["id"]
    updated = client.patch(f"/api/v1/bio/blocks/{block_id}", json={"payload": {"text": "After"}})
    assert updated.status_code == 200, updated.text
    current = client.get("/api/v1/bio/profile").json()
    rejected = _save(client, baseline["version"], {"status": "published"}, [])
    assert rejected.status_code == 409, rejected.text
    assert client.get("/api/v1/bio/profile").json() == current


def test_document_rejects_another_owners_block(client_factory):
    first = client_factory(user_id="doc-first", email="first@links.test")
    second = client_factory(user_id="doc-second", email="second@links.test")
    foreign = _save(first, None, {"username": "first_doc"}, [_header("Foreign")]).json()
    own = _save(second, None, {"username": "second_doc"}, [_header("Own")]).json()
    rejected = _save(second, own["version"], {"status": "published"},
                     [_header("Foreign", id=foreign["blocks"][0]["id"])])
    assert rejected.status_code == 404, rejected.text
    assert second.get("/api/v1/bio/profile").json() == own
    assert first.get("/api/v1/bio/profile").json() == foreign
