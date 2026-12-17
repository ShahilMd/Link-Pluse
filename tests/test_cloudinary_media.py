import hashlib
import uuid

import httpx
from pydantic import SecretStr

from app import cloudinary_media
from app.config import get_env


def test_signed_upload_and_destroy(monkeypatch):
    monkeypatch.setattr(get_env, "CLOUDINARY_CLOUD_NAME", "demo")
    monkeypatch.setattr(get_env, "CLOUDINARY_API_KEY", SecretStr("test-key"))
    monkeypatch.setattr(get_env, "CLOUDINARY_API_SECRET", SecretStr("test-secret"))
    media_id = uuid.uuid4()
    public_id = f"linkpulse/bio/{media_id.hex}"
    delivery_url = f"https://res.cloudinary.com/demo/image/upload/v1/{public_id}.png"
    calls = []

    def post(url, **kwargs):
        data = kwargs["data"].copy()
        signature = data.pop("signature")
        assert data.pop("api_key") == "test-key"
        assert data["public_id"] == public_id
        signed = "&".join(f"{key}={value}" for key, value in sorted(data.items()))
        assert signature == hashlib.sha256((signed + "test-secret").encode()).hexdigest()
        calls.append(url.rsplit("/", 1)[1])
        if calls[-1] == "upload":
            assert data["overwrite"] == "false"
            assert kwargs["files"]["file"] == ("image", b"image", "image/png")
            result = {"secure_url": delivery_url}
        else:
            assert data["invalidate"] == "true"
            assert kwargs["files"] is None
            result = {"result": "not found"}
        return httpx.Response(200, json=result, request=httpx.Request("POST", url))

    monkeypatch.setattr(cloudinary_media.httpx, "post", post)
    assert cloudinary_media.upload_image(media_id, b"image", "image/png") == delivery_url
    cloudinary_media.delete_image(media_id)
    assert calls == ["upload", "destroy"]


def test_legacy_image_is_still_served(client, anonymous_client, test_connection):
    from sqlalchemy import insert, select

    from app.models import BioMedia, User

    assert client.get("/api/v1/bio/media").status_code == 200
    owner = test_connection.execute(select(User.id)).scalar_one()
    media_id = uuid.uuid4()
    test_connection.execute(insert(BioMedia).values(
        id=media_id, owner_id=owner, content_type="image/png", content=b"legacy image bytes",
    ))
    response = anonymous_client.get(f"/api/v1/public/bio-media/{media_id.hex}")
    assert response.status_code == 200
    assert response.content == b"legacy image bytes"
