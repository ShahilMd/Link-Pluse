import csv
from io import BytesIO, StringIO

from PIL import Image


def _claim(client, **fields):
    response = client.put("/api/v1/bio/profile", json={"username": "creator", **fields})
    assert response.status_code == 201, response.text
    return response.json()


def test_media_validation_and_header_persistence(client, anonymous_client, monkeypatch):
    from app import cloudinary_media

    stored_images = {}
    cdn_url = "https://res.cloudinary.com/test/image/upload/linkpulse/bio/image.png"

    def upload(media_id, data, content_type):
        assert content_type == "image/png"
        stored_images[media_id] = data
        return cdn_url

    monkeypatch.setattr(cloudinary_media, "upload_image", upload)
    monkeypatch.setattr(cloudinary_media, "delete_image", lambda media_id: stored_images.pop(media_id))
    image = BytesIO()
    Image.new("RGB", (12, 8), "orange").save(image, format="PNG")
    headers = {"Content-Type": "image/png"}
    assert client.post("/api/v1/bio/media", content=b"not an image", headers=headers).status_code == 422
    upload = client.post("/api/v1/bio/media", content=image.getvalue(), headers=headers)
    assert upload.status_code == 201, upload.text
    media = upload.json()
    path = media["url"].removeprefix("https://links.test")
    served = anonymous_client.get(path, follow_redirects=False)
    assert served.status_code == 307
    assert served.headers["location"] == cdn_url
    with Image.open(BytesIO(next(iter(stored_images.values())))) as stored:
        assert stored.size == (12, 8)
        assert stored.getpixel((0, 0)) == (255, 165, 0)
    header = {"layout": "banner", "banner_url": media["url"], "name_font": "geist", "name_color": "#333333"}
    assert _claim(client, avatar_url=media["url"], header=header)["header"] == header
    assert client.put("/api/v1/bio/profile", json={"status": "published"}).status_code == 200
    public = anonymous_client.get("/api/v1/public/bio/creator")
    assert public.json()["header"] == header
    assert client.get("/api/v1/bio/media").json() == [media]
    assert anonymous_client.delete(f'/api/v1/bio/media/{media["id"]}').status_code == 401
    assert client.delete(f'/api/v1/bio/media/{media["id"]}').status_code == 204
    assert anonymous_client.get(path).status_code == 404
    assert stored_images == {}


def test_preferences_round_trip(client, anonymous_client):
    path = "/api/v1/preferences"
    assert anonymous_client.get(path).status_code == 401
    assert client.get(path).json() == {"analyticsRange": 30, "includeBots": False, "smartRouting": True}
    value = {"analyticsRange": 90, "includeBots": True, "smartRouting": False}
    assert client.put(path, json=value).json() == value
    assert client.get(path).json() == value
    assert client.put(path, json={**value, "analyticsRange": 12}).status_code == 422


def test_bio_blocks_and_private_form_submissions(client, anonymous_client):
    _claim(client, social_icons=[{"platform": "threads", "url": "https://www.threads.com/@creator"}])
    blocks = [
        {"type": "collection", "title": "Work", "payload": {"links": [{"title": "Portfolio", "url": "https://example.com/work"}]}},
        {"type": "product", "title": "Guide", "url": "https://example.com/guide"},
        {"type": "form", "title": "Updates", "payload": {"description": "Monthly"}},
    ]
    for data in blocks:
        response = client.post("/api/v1/bio/blocks", json=data)
        assert response.status_code == 201, response.text
    block_id = response.json()["id"]
    collect = f"/api/v1/public/bio/creator/forms/{block_id}/submissions"
    read = f"/api/v1/bio/forms/{block_id}/submissions"
    value = {"email": "creator@example.com"}
    assert anonymous_client.post(collect, json=value).status_code == 204
    assert client.get(read).json() == []
    assert client.put("/api/v1/bio/profile", json={"status": "published"}).status_code == 200
    assert anonymous_client.post(collect, json=value).status_code == 204
    assert anonymous_client.post(collect, json=value).status_code == 204
    assert anonymous_client.get(read).status_code == 401
    rows = client.get(read).json()
    assert len(rows) == 1 and rows[0]["email"] == value["email"]
    assert client.delete(f'{read}/{rows[0]["id"]}').status_code == 204
    assert client.get(read).json() == []
    public = anonymous_client.get("/api/v1/public/bio/creator").json()
    assert [block["type"] for block in public["blocks"]] == ["collection", "product", "form"]


def test_new_csv_reports(client, anonymous_client):
    for path, columns in (
        ("/api/v1/analytics/links.csv", ["date", "total_clicks", "app_routing_attempts"]),
        ("/api/v1/bio/analytics.csv", ["date", "page_views", "block_clicks"]),
    ):
        assert anonymous_client.get(path).status_code == 401
        response = client.get(path)
        assert response.status_code == 200, response.text
        assert response.headers["content-type"].startswith("text/csv")
        assert response.headers["cache-control"] == "no-store"
        assert columns in list(csv.reader(StringIO(response.text)))


def test_qr_and_resource_export(client, anonymous_client):
    link = client.post("/api/v1/links", json={"original_url": "https://example.com/article"})
    assert link.status_code == 201, link.text
    link_id = link.json()["id"]
    assert client.get(f"/api/v1/links/{link_id}/analytics.csv").status_code == 200
    _claim(client)
    assert client.get("/api/v1/bio/qr.png").status_code == 404
    assert client.put("/api/v1/bio/profile", json={"status": "published"}).status_code == 200
    for url in (f"/api/v1/links/{link_id}/qr.png", "/api/v1/bio/qr.png"):
        assert anonymous_client.get(url).status_code == 401
        png = client.get(url)
        assert png.status_code == 200
        assert png.headers["content-type"] == "image/png"
        assert png.content.startswith(b"\x89PNG\r\n\x1a\n")
    assert anonymous_client.get("/api/v1/account/resource-export").status_code == 401
    data = client.get("/api/v1/account/resource-export").json()
    assert data["smart_links"][0]["original_url"] == "https://example.com/article"
    assert data["bio"]["username"] == "creator"
