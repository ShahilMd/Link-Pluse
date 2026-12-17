"""Signed Cloudinary requests for LinkPulse-owned bio assets."""

import hashlib
import re
import time
import uuid
from urllib.parse import unquote, urlsplit

import httpx

from app.config import get_env


class MediaStorageError(RuntimeError):
    """Cloudinary configuration or request failed."""


def _credentials() -> tuple[str, str, str]:
    raw = get_env.CLOUDINARY_URL
    try:
        url = urlsplit(raw.get_secret_value().removeprefix("CLOUDINARY_URL=").strip()) if raw else None
        cloud = get_env.CLOUDINARY_CLOUD_NAME or (url.hostname if url and url.scheme == "cloudinary" else None)
        key = get_env.CLOUDINARY_API_KEY
        secret = get_env.CLOUDINARY_API_SECRET
        api_key = key.get_secret_value() if key else unquote(url.username or "") if url else ""
        api_secret = secret.get_secret_value() if secret else unquote(url.password or "") if url else ""
    except ValueError:
        raise MediaStorageError("Invalid Cloudinary configuration.") from None
    if not cloud or not re.fullmatch(r"[a-zA-Z0-9_-]+", cloud) or not api_key or not api_secret:
        raise MediaStorageError("Cloudinary is not configured.")
    return cloud, api_key, api_secret


def _request(action: str, media_id: uuid.UUID, data: bytes | None = None, content_type: str = "") -> dict:
    cloud, api_key, secret = _credentials()
    params = {"public_id": f"linkpulse/bio/{media_id.hex}", "timestamp": str(int(time.time()))}
    if action == "upload":
        params["overwrite"] = "false"
    else:
        params["invalidate"] = "true"
    signed = "&".join(f"{key}={value}" for key, value in sorted(params.items()))
    signature = hashlib.sha256((signed + secret).encode()).hexdigest()
    try:
        response = httpx.post(
            f"https://api.cloudinary.com/v1_1/{cloud}/image/{action}",
            data={**params, "api_key": api_key, "signature": signature},
            files={"file": ("image", data, content_type)} if data is not None else None,
            timeout=12,
        )
        response.raise_for_status()
        result = response.json()
    except (httpx.HTTPError, ValueError):
        raise MediaStorageError("Cloudinary request failed.") from None
    if not isinstance(result, dict):
        raise MediaStorageError("Invalid Cloudinary response.")
    return result


def upload_image(media_id: uuid.UUID, data: bytes, content_type: str) -> str:
    result = _request("upload", media_id, data, content_type)
    url = result.get("secure_url")
    cloud, _, _ = _credentials()
    if not isinstance(url, str) or not url.startswith(f"https://res.cloudinary.com/{cloud}/image/upload/"):
        raise MediaStorageError("Invalid Cloudinary image URL.")
    return url


def delete_image(media_id: uuid.UUID) -> None:
    if _request("destroy", media_id).get("result") not in {"ok", "not found"}:
        raise MediaStorageError("Cloudinary image deletion failed.")
