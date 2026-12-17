"""Owner-scoped preferences and bounded image storage."""

import logging
import uuid
from io import BytesIO
from typing import Literal

import qrcode
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import RedirectResponse
from PIL import Image, ImageOps, UnidentifiedImageError
from pydantic import BaseModel, ConfigDict
from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app.auth.deps import get_current_user
from app.auth.tokens import AuthenticatedUser
from app.config import get_env
from app import cloudinary_media
from app.database import get_db
from app.models import BioBlock, BioFormSubmission, BioMedia, BioProfile, Campaign, ShortLink, User

router = APIRouter(prefix="/api/v1", tags=["Creator"])
logger = logging.getLogger(__name__)
MAX_IMAGE_BYTES = 5 * 1024 * 1024
MEDIA_LIMIT = 25
IMAGE_TYPES = {"JPEG": "image/jpeg", "PNG": "image/png", "WEBP": "image/webp"}


class WorkspacePreferences(BaseModel):
    model_config = ConfigDict(extra="forbid")

    analyticsRange: Literal[7, 30, 90] = 30
    includeBots: bool = False
    smartRouting: bool = True


class MediaOut(BaseModel):
    id: uuid.UUID
    url: str
    content_type: str


def _commit(db: Session) -> None:
    try:
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        logger.exception("Could not save creator data")
        raise HTTPException(503, "Could not save your changes. Please retry.")


@router.get("/preferences", response_model=WorkspacePreferences)
def get_preferences(
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(get_current_user),
) -> WorkspacePreferences:
    value = db.scalar(select(User.workspace_preferences).where(User.id == uuid.UUID(user.id)))
    return WorkspacePreferences.model_validate(value or {})


@router.put("/preferences", response_model=WorkspacePreferences)
def save_preferences(
    preferences: WorkspacePreferences,
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(get_current_user),
) -> WorkspacePreferences:
    account = db.get(User, uuid.UUID(user.id))
    if account is None:
        raise HTTPException(404, "Account unavailable.")
    account.workspace_preferences = preferences.model_dump()
    _commit(db)
    return preferences


def _store_image(db: Session, owner_id: uuid.UUID, data: bytes, content_type: str) -> MediaOut:
    try:
        with Image.open(BytesIO(data), formats=list(IMAGE_TYPES)) as image:
            format_name = image.format
            if (
                IMAGE_TYPES.get(format_name) != content_type
                or image.width * image.height > 16_000_000
                or getattr(image, "is_animated", False)
            ):
                raise HTTPException(422, "Choose a static JPG, PNG or WebP up to 16 megapixels.")
            image.verify()
        with Image.open(BytesIO(data), formats=[format_name]) as image:
            image.load()
            oriented = ImageOps.exif_transpose(image)
            mode = "RGBA" if format_name != "JPEG" and ("A" in oriented.getbands() or "transparency" in oriented.info) else "RGB"
            pixels = oriented.convert(mode)
            pixels.info.clear()
            output = BytesIO()
            pixels.save(output, format=format_name)
            data = output.getvalue()
            if len(data) > MAX_IMAGE_BYTES:
                raise HTTPException(413, "The processed image is larger than 5 MB.")
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError):
        raise HTTPException(422, "The image could not be read.")

    base = (get_env.PUBLIC_BASE_URL or "").rstrip("/")
    if not base:
        raise HTTPException(503, "Image hosting is not configured.")
    account = db.scalar(select(User.id).where(User.id == owner_id).with_for_update())
    if account is None:
        raise HTTPException(404, "Account unavailable.")
    count = db.scalar(select(func.count()).select_from(BioMedia).where(BioMedia.owner_id == owner_id))
    if count >= MEDIA_LIMIT:
        raise HTTPException(409, f"Your account can store up to {MEDIA_LIMIT} images.")
    media_id = uuid.uuid4()
    try:
        cloudinary_url = cloudinary_media.upload_image(media_id, data, content_type)
    except cloudinary_media.MediaStorageError as error:
        db.rollback()
        logger.warning("Bio image upload failed for %s: %s", media_id, error)
        raise HTTPException(503, "Image storage is temporarily unavailable.") from None
    db.add(BioMedia(
        id=media_id, owner_id=owner_id, cloudinary_url=cloudinary_url, content_type=content_type,
    ))
    try:
        _commit(db)
    except HTTPException:
        try:
            cloudinary_media.delete_image(media_id)
        except cloudinary_media.MediaStorageError:
            logger.error("Could not remove unattached Cloudinary image %s", media_id)
        raise
    return MediaOut(
        id=media_id, url=f"{base}/api/v1/public/bio-media/{media_id.hex}", content_type=content_type,
    )


@router.post("/bio/media", status_code=201, response_model=MediaOut)
async def upload_image(
    request: Request,
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(get_current_user),
) -> MediaOut:
    if not user.email_verified:
        raise HTTPException(403, "Verify your email before uploading images.")
    content_type = request.headers.get("content-type", "").split(";", 1)[0].strip().lower()
    if content_type not in IMAGE_TYPES.values():
        raise HTTPException(415, "Choose a JPG, PNG or WebP image.")
    data = bytearray()
    async for chunk in request.stream():
        if len(data) + len(chunk) > MAX_IMAGE_BYTES:
            raise HTTPException(413, "Images must be 5 MB or smaller.")
        data.extend(chunk)
    return await run_in_threadpool(_store_image, db, uuid.UUID(user.id), bytes(data), content_type)


@router.get("/public/bio-media/{media_id}", response_class=Response)
def read_image(media_id: uuid.UUID, db: Session = Depends(get_db)) -> Response:
    media = db.get(BioMedia, media_id)
    if media is None:
        raise HTTPException(404, "Image not found.")
    if media.cloudinary_url:
        return RedirectResponse(media.cloudinary_url, headers={"Cache-Control": "no-store"})
    return Response(
        media.content,
        media_type=media.content_type,
        headers={"X-Content-Type-Options": "nosniff", "Cache-Control": "no-store"},
    )


@router.get("/bio/media", response_model=list[MediaOut])
def list_images(
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(get_current_user),
) -> list[MediaOut]:
    base = (get_env.PUBLIC_BASE_URL or "").rstrip("/")
    rows = db.execute(
        select(BioMedia.id, BioMedia.content_type).where(BioMedia.owner_id == uuid.UUID(user.id))
    )
    return [
        MediaOut(id=media_id, url=f"{base}/api/v1/public/bio-media/{media_id.hex}", content_type=content_type)
        for media_id, content_type in rows
    ]


@router.delete("/bio/media/{media_id}", status_code=204)
def delete_image(
    media_id: uuid.UUID,
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(get_current_user),
) -> Response:
    media = db.scalar(select(BioMedia).where(BioMedia.id == media_id, BioMedia.owner_id == uuid.UUID(user.id)).with_for_update())
    if media is None:
        raise HTTPException(404, "Image not found.")
    if media.cloudinary_url:
        try:
            cloudinary_media.delete_image(media_id)
        except cloudinary_media.MediaStorageError:
            db.rollback()
            raise HTTPException(503, "Image storage is temporarily unavailable.") from None
    db.delete(media)
    _commit(db)
    return Response(status_code=204)


@router.get("/links/{link_id}/qr.png", response_class=Response)
def get_link_qr(
    link_id: int,
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(get_current_user),
) -> Response:
    code = db.scalar(
        select(ShortLink.short_code).where(
            ShortLink.id == link_id,
            ShortLink.owner_id == uuid.UUID(user.id),
            ShortLink.status != "deleted",
        )
    )
    if code is None:
        raise HTTPException(404, "Link not found.")
    base = (get_env.PUBLIC_BASE_URL or "").rstrip("/")
    if not base:
        raise HTTPException(503, "The public link origin is not configured.")
    return _qr_image(f"{base}/{code}", f"link-{link_id}-qr.png")


@router.get("/bio/qr.png", response_class=Response)
def get_bio_qr(
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(get_current_user),
) -> Response:
    username = db.scalar(select(BioProfile.username).where(
        BioProfile.owner_id == uuid.UUID(user.id), BioProfile.status == "published",
    ))
    if username is None:
        raise HTTPException(404, "No published bio page was found.")
    base = (get_env.PUBLIC_BASE_URL or "").rstrip("/")
    if not base:
        raise HTTPException(503, "The public link origin is not configured.")
    return _qr_image(f"{base}/@{username}", "bio-qr.png")


def _qr_image(url: str, filename: str) -> Response:
    output = BytesIO()
    qrcode.make(url, box_size=8, border=4).save(output, format="PNG")
    return Response(
        output.getvalue(), media_type="image/png",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.get("/account/resource-export")
def export_account_resources(
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(get_current_user),
) -> dict:
    owner_id = uuid.UUID(user.id)
    profile = db.get(User, owner_id)
    if profile is None:
        raise HTTPException(404, "Account unavailable.")

    links = db.execute(
        select(ShortLink.id, ShortLink.short_code, ShortLink.original_url, ShortLink.title,
               ShortLink.campaign_id, ShortLink.status, ShortLink.created_at)
        .where(ShortLink.owner_id == owner_id).order_by(ShortLink.id)
    ).mappings()
    campaigns = db.execute(
        select(Campaign.id, Campaign.name, Campaign.created_at)
        .where(Campaign.owner_id == owner_id).order_by(Campaign.id)
    ).mappings()
    bio = db.execute(
        select(BioProfile.id, BioProfile.username, BioProfile.display_name, BioProfile.bio,
               BioProfile.avatar_url, BioProfile.header, BioProfile.social_icons, BioProfile.theme,
               BioProfile.seo_title, BioProfile.seo_description, BioProfile.status)
        .where(BioProfile.owner_id == owner_id)
    ).mappings().one_or_none()
    blocks = db.execute(
        select(BioBlock.id, BioBlock.type, BioBlock.title, BioBlock.url, BioBlock.short_link_id,
               BioBlock.payload, BioBlock.is_visible, BioBlock.sort_order)
        .join(BioProfile, BioBlock.profile_id == BioProfile.id)
        .where(BioProfile.owner_id == owner_id).order_by(BioBlock.sort_order, BioBlock.id)
    ).mappings()
    submissions = db.execute(
        select(BioFormSubmission.id, BioFormSubmission.block_id, BioFormSubmission.email,
               BioFormSubmission.created_at)
        .join(BioBlock, BioFormSubmission.block_id == BioBlock.id)
        .join(BioProfile, BioBlock.profile_id == BioProfile.id)
        .where(BioProfile.owner_id == owner_id).order_by(BioFormSubmission.id)
    ).mappings()
    return {
        "profile": {"email": profile.email, "display_name": profile.display_name, "plan": profile.plan},
        "workspace_preferences": get_preferences(db, user),
        "smart_links": [dict(row) for row in links],
        "campaigns": [dict(row) for row in campaigns],
        "bio": dict(bio) if bio else None,
        "bio_blocks": [dict(row) for row in blocks],
        "form_submissions": [dict(row) for row in submissions],
        "media": list_images(db, user),
    }
