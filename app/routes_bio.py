"""Endpoints for the creator's public page (bio pages pillar).

Everything here is owner scoped: a page is only ever read or written
through the account that owns it. There is no route that takes a page id,
so one creator cannot address another creator's page at all
(DATABASE_SCHEMA.md section 2, invariant 1).
"""

from __future__ import annotations

import logging
import uuid
from datetime import date, datetime

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from pydantic import BaseModel
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.analytics import report_range
from app.analytics_csv import report_csv
from app.bio_analytics import bio_report
from app.auth.deps import get_current_user
from app.auth.tokens import AuthenticatedUser
from app.database import get_db
from app.models import BioBlock, BioFormSubmission, BioProfile, ShortLink, User
from app.schemas import BioAnalyticsOut
from app.schemas_bio import (
    MAX_BLOCKS,
    BioBlockCreate,
    BioBlockOut,
    BioBlockReorder,
    BioBlockUpdate,
    BioDocumentBlock,
    BioDocumentSave,
    BioProfileOut,
    BioProfileUpdate,
    InvalidBlock,
    SocialIcon,
    ThemePresetOut,
    UsernameAvailability,
    ValidatedBlock,
    validate_block,
)
from app.themes import (
    BioTheme,
    ThemeContrastError,
    ThemeError,
    ThemeNotAllowed,
    preset_catalogue,
    validate_theme,
)
from app.validation import InvalidUsername, is_reserved_username, normalize_username

logger = logging.getLogger(__name__)

bio_router = APIRouter(
    prefix="/api/v1/bio",
    tags=["Bio"],
)

USERNAME_TAKEN_MESSAGE = "That username is already taken."
PROFILE_NOT_FOUND_MESSAGE = "You have not claimed a username yet."
UNVERIFIED_MESSAGE = "Verify your email address before claiming a public page."
USERNAME_REQUIRED_MESSAGE = "A username is required to create your page."
SHORT_LINK_NOT_FOUND_MESSAGE = "No link found with that id."
SOCIAL_ROW_CONFLICT_MESSAGE = "A page can place the social icons row only once."
BLOCK_NOT_FOUND_MESSAGE = "No block found with that id."
TOO_MANY_BLOCKS_MESSAGE = f"A page can hold at most {MAX_BLOCKS} blocks."
REORDER_MISMATCH_MESSAGE = (
    "The reorder list must contain every block of the page exactly once."
)
SAVE_BLOCK_FAILED_MESSAGE = "Could not save the block. Please retry."

#: Text fields that are copied straight from the request when provided.
_SIMPLE_FIELDS = (
    "display_name",
    "bio",
    "avatar_url",
    "seo_title",
    "seo_description",
    "status",
)


def _owner_id(current_user: AuthenticatedUser) -> uuid.UUID:
    return uuid.UUID(current_user.id)


def _load_profile(db: Session, owner_id: uuid.UUID) -> BioProfile | None:
    """Return the page of one owner, or None when they have none."""
    return db.scalar(
        select(BioProfile).where(BioProfile.owner_id == owner_id)
    )


def _plan_for(db: Session, owner_id: uuid.UUID) -> str:
    """Return the creator's plan, defaulting to the free tier."""
    return db.scalar(select(User.plan).where(User.id == owner_id)) or "free"


def _validated_theme_or_error(theme: BioTheme, plan: str) -> dict:
    """Check a theme against the plan and the contrast floor.

    A paid-only theme answers 403 (the same answer as any other locked
    feature) and a theme that cannot be read answers 422, so the editor can
    show the offence next to the control that caused it.
    """
    try:
        validate_theme(theme, plan)
    except ThemeNotAllowed as error:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(error),
        ) from error
    except ThemeContrastError as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(error),
        ) from error
    except ThemeError as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(error),
        ) from error

    return theme.to_storage()


def _apply_changes(
    profile: BioProfile,
    payload: BioProfileUpdate,
    plan: str,
) -> None:
    """Copy the fields the creator actually sent onto the profile.

    ``model_fields_set`` is what makes a partial save safe: a field that is
    absent keeps its stored value, so a second tab cannot blank a page by
    saving a form it loaded earlier.
    """
    provided = payload.model_fields_set

    for field in _SIMPLE_FIELDS:
        if field in provided:
            setattr(profile, field, getattr(payload, field))

    if "header" in provided:
        profile.header = payload.header.model_dump() if payload.header else None

    if "social_icons" in provided:
        profile.social_icons = [
            icon.model_dump() for icon in (payload.social_icons or [])
        ]

    if "theme" in provided:
        profile.theme = _validated_theme_or_error(
            payload.theme or BioTheme(),
            plan,
        )


def _profile_out(
    profile: BioProfile,
    blocks: list[BioBlock],
) -> BioProfileOut:
    return BioProfileOut(
        id=profile.id,
        username=str(profile.username),
        display_name=profile.display_name,
        bio=profile.bio,
        avatar_url=profile.avatar_url,
        header=profile.header,
        social_icons=[
            SocialIcon(**icon) for icon in (profile.social_icons or [])
        ],
        theme=BioTheme(**(profile.theme or {})),
        seo_title=profile.seo_title,
        seo_description=profile.seo_description,
        status=profile.status,
        created_at=profile.created_at,
        updated_at=profile.updated_at,
        blocks=[BioBlockOut.model_validate(block) for block in blocks],
    )


def _flush_or_conflict(db: Session) -> None:
    """Flush inside a savepoint and translate a taken username into 409.

    The savepoint keeps the surrounding transaction usable, so the request
    can still answer cleanly after the database rejects the claim.
    """
    try:
        with db.begin_nested():
            db.flush()
    except IntegrityError as error:
        if not _is_unique_violation(error):
            logger.exception("Failed to flush the bio page")
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Could not save your page. Please retry.",
            ) from error

        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=USERNAME_TAKEN_MESSAGE,
        ) from error


def _is_unique_violation(error: IntegrityError) -> bool:
    """Return True only for a unique constraint violation (SQLSTATE 23505)."""
    sqlstate = getattr(getattr(error, "orig", None), "sqlstate", None)

    return sqlstate == "23505"


# --- Blocks ---------------------------------------------------------------


def _require_profile(db: Session, owner_id: uuid.UUID) -> BioProfile:
    """Return the caller's page or 404 when it has not been claimed."""
    profile = _load_profile(db, owner_id)

    if profile is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=PROFILE_NOT_FOUND_MESSAGE,
        )

    return profile


def _lock_profile(db: Session, profile_id: int) -> None:
    """Serialize the ordering writes of one page.

    Appending, reordering and deleting all change the dense ordering, so
    they take a row lock on the page first and cannot interleave
    (BIO_PAGES.md 2.2).
    """
    db.execute(
        select(BioProfile.id)
        .where(BioProfile.id == profile_id)
        .with_for_update()
    )


def _page_blocks(
    db: Session, profile_id: int, *, for_update: bool = False,
) -> list[BioBlock]:
    statement = (
        select(BioBlock)
        .where(BioBlock.profile_id == profile_id)
        .order_by(BioBlock.sort_order, BioBlock.id)
    )
    if for_update:
        statement = statement.with_for_update()
    return list(db.scalars(statement))


def _compact(db: Session, profile_id: int) -> None:
    """Renumber one page to a dense 0..n-1 order, keeping the current one."""
    for position, block in enumerate(_page_blocks(db, profile_id)):
        block.sort_order = position


def _validate_or_422(
    *,
    type: str,
    title: str | None,
    url: str | None,
    short_link_id: int | None,
    payload: dict | None,
) -> ValidatedBlock:
    try:
        return validate_block(
            type=type,
            title=title,
            url=url,
            short_link_id=short_link_id,
            payload=payload,
        )
    except InvalidBlock as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(error),
        ) from error


def _resolve_short_link(
    db: Session,
    owner_id: uuid.UUID,
    short_link_id: int,
) -> int:
    """Return an owned, non-deleted smart link ID, or 404.

    A valid id is not authorization: another creator's link is reported as
    missing, exactly like a link that does not exist (FR-02).
    """
    link_id = db.scalar(
        select(ShortLink.id).where(
            ShortLink.id == short_link_id,
            ShortLink.owner_id == owner_id,
            ShortLink.status != "deleted",
        )
    )

    if link_id is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=SHORT_LINK_NOT_FOUND_MESSAGE,
        )

    return link_id


def _ensure_single_social_row(
    db: Session,
    profile_id: int,
    *,
    exclude_block_id: int | None = None,
) -> None:
    """Enforce the once-per-page social row before the insert is attempted.

    The partial unique index is the real guard; this check exists so the
    creator gets a 409 instead of a database error.
    """
    statement = select(BioBlock.id).where(
        BioBlock.profile_id == profile_id,
        BioBlock.type == "social_icons",
    )

    if exclude_block_id is not None:
        statement = statement.where(BioBlock.id != exclude_block_id)

    if db.scalar(statement) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=SOCIAL_ROW_CONFLICT_MESSAGE,
        )


def _store_block(block: BioBlock, fields: ValidatedBlock) -> None:
    block.type = fields.type
    block.title = fields.title
    block.url = fields.url
    block.short_link_id = fields.short_link_id
    block.payload = fields.payload


def _flush_block(db: Session) -> None:
    """Flush a block write, translating the guards into HTTP answers."""
    try:
        with db.begin_nested():
            db.flush()
    except IntegrityError as error:
        if _is_unique_violation(error):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=SOCIAL_ROW_CONFLICT_MESSAGE,
            ) from error

        logger.exception("Failed to store a bio block")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=SAVE_BLOCK_FAILED_MESSAGE,
        ) from error


def _commit_blocks(db: Session) -> None:
    try:
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        logger.exception("Failed to commit a bio block write")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=SAVE_BLOCK_FAILED_MESSAGE,
        )


def _own_block(db: Session, profile_id: int, block_id: int) -> BioBlock:
    block = db.scalar(
        select(BioBlock)
        .where(
            BioBlock.id == block_id,
            BioBlock.profile_id == profile_id,
        )
        .with_for_update()
    )

    if block is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=BLOCK_NOT_FOUND_MESSAGE,
        )

    return block


@bio_router.post(
    "/blocks",
    response_model=BioBlockOut,
    status_code=status.HTTP_201_CREATED,
)
def create_block(
    payload: BioBlockCreate,
    db: Session = Depends(get_db),
    current_user: AuthenticatedUser = Depends(get_current_user),
):
    """Append a block to the end of the creator's page."""
    profile = _require_profile(db, _owner_id(current_user))
    _lock_profile(db, profile.id)

    count = db.scalar(
        select(func.count()).select_from(BioBlock).where(
            BioBlock.profile_id == profile.id
        )
    ) or 0

    if count >= MAX_BLOCKS:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=TOO_MANY_BLOCKS_MESSAGE,
        )

    fields = _validate_or_422(
        type=payload.type,
        title=payload.title,
        url=payload.url,
        short_link_id=payload.short_link_id,
        payload=payload.payload,
    )

    if fields.short_link_id is not None:
        _resolve_short_link(db, profile.owner_id, fields.short_link_id)

    if fields.type == "social_icons":
        _ensure_single_social_row(db, profile.id)

    next_order = db.scalar(
        select(func.coalesce(func.max(BioBlock.sort_order), -1)).where(
            BioBlock.profile_id == profile.id
        )
    ) + 1

    block = BioBlock(
        profile_id=profile.id,
        sort_order=next_order,
        is_visible=payload.is_visible,
    )

    _store_block(block, fields)
    db.add(block)
    _flush_block(db)
    _commit_blocks(db)
    db.refresh(block)

    return BioBlockOut.model_validate(block)


@bio_router.patch("/blocks/{block_id}", response_model=BioBlockOut)
def update_block(
    block_id: int,
    payload: BioBlockUpdate,
    db: Session = Depends(get_db),
    current_user: AuthenticatedUser = Depends(get_current_user),
):
    """Change one block, validating the state it will end up in."""
    profile = _require_profile(db, _owner_id(current_user))
    _lock_profile(db, profile.id)
    block = _own_block(db, profile.id, block_id)

    provided = payload.model_fields_set

    def effective(name: str, stored):
        return getattr(payload, name) if name in provided else stored

    effective_type = (effective("type", block.type) or block.type)

    # A payload belongs to one block type: the style of a link means
    # nothing to a divider, so a type change starts from a clean payload
    # unless the request brings its own.
    if "payload" in provided:
        effective_payload = payload.payload
    elif effective_type != block.type:
        effective_payload = {}
    else:
        effective_payload = block.payload

    fields = _validate_or_422(
        type=effective_type,
        title=effective("title", block.title),
        url=effective("url", block.url),
        short_link_id=effective("short_link_id", block.short_link_id),
        payload=effective_payload,
    )

    if fields.short_link_id is not None:
        _resolve_short_link(db, profile.owner_id, fields.short_link_id)

    if fields.type == "social_icons" and block.type != "social_icons":
        _ensure_single_social_row(
            db,
            profile.id,
            exclude_block_id=block.id,
        )

    _store_block(block, fields)

    if "is_visible" in provided and payload.is_visible is not None:
        block.is_visible = payload.is_visible

    _flush_block(db)
    _commit_blocks(db)
    db.refresh(block)

    return BioBlockOut.model_validate(block)


@bio_router.post("/blocks/reorder", status_code=status.HTTP_204_NO_CONTENT)
def reorder_blocks(
    payload: BioBlockReorder,
    db: Session = Depends(get_db),
    current_user: AuthenticatedUser = Depends(get_current_user),
):
    """Rewrite the whole order of a page in one transaction."""
    profile = _require_profile(db, _owner_id(current_user))
    _lock_profile(db, profile.id)

    blocks = list(
        db.scalars(
            select(BioBlock)
            .where(BioBlock.profile_id == profile.id)
            .order_by(BioBlock.id)
            .with_for_update()
        ).all()
    )

    by_id = {block.id: block for block in blocks}

    if (
        len(payload.ordered_ids) != len(set(payload.ordered_ids))
        or set(payload.ordered_ids) != set(by_id)
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=REORDER_MISMATCH_MESSAGE,
        )

    for position, ordered_id in enumerate(payload.ordered_ids):
        by_id[ordered_id].sort_order = position

    _commit_blocks(db)

    return Response(status_code=status.HTTP_204_NO_CONTENT)


@bio_router.delete("/blocks/{block_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_block(
    block_id: int,
    db: Session = Depends(get_db),
    current_user: AuthenticatedUser = Depends(get_current_user),
):
    """Remove one block and close the gap in the order."""
    profile = _require_profile(db, _owner_id(current_user))
    _lock_profile(db, profile.id)

    block = _own_block(db, profile.id, block_id)

    db.delete(block)
    db.flush()
    _compact(db, profile.id)
    _commit_blocks(db)

    return Response(status_code=status.HTTP_204_NO_CONTENT)


@bio_router.get("/themes", response_model=list[ThemePresetOut])
def list_themes():
    """Return the preset gallery.

    Public on purpose: the editor, the marketing gallery and the public
    renderer all read the same presets from this one place.
    """
    return preset_catalogue()


@bio_router.get("/username-available", response_model=UsernameAvailability)
def check_username_available(
    u: str = Query(min_length=1, max_length=40),
    db: Session = Depends(get_db),
    current_user: AuthenticatedUser = Depends(get_current_user),
):
    """Answer the as-you-type username check.

    The answer is advisory. Two creators can still race for the same name;
    the unique constraint picks one and the other receives a 409.
    """
    candidate = (u or "").strip().lower()

    try:
        username = normalize_username(u)
    except InvalidUsername as error:
        return UsernameAvailability(
            available=False,
            reason="reserved" if is_reserved_username(candidate) else "invalid",
            message=str(error),
        )

    row = db.execute(
        select(BioProfile.id, BioProfile.owner_id).where(
            BioProfile.username == username
        )
    ).first()

    if row is None or row.owner_id == _owner_id(current_user):
        return UsernameAvailability(available=True)

    return UsernameAvailability(
        available=False,
        reason="taken",
        message=USERNAME_TAKEN_MESSAGE,
    )


@bio_router.get("/profile", response_model=BioProfileOut)
def read_profile(
    db: Session = Depends(get_db),
    current_user: AuthenticatedUser = Depends(get_current_user),
):
    """Return the signed in creator's page and its blocks."""
    profile = _load_profile(db, _owner_id(current_user))

    if profile is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=PROFILE_NOT_FOUND_MESSAGE,
        )

    return _profile_out(profile, _page_blocks(db, profile.id))


def _write_profile(
    db: Session, profile: BioProfile | None, payload: BioProfileUpdate,
    user: AuthenticatedUser,
) -> BioProfile:
    if (profile is None or payload.status == "published") and not user.email_verified:
        raise HTTPException(status_code=403, detail=UNVERIFIED_MESSAGE)

    plan = _plan_for(db, _owner_id(user))
    if profile is None:
        if payload.username is None:
            raise HTTPException(status_code=422, detail=USERNAME_REQUIRED_MESSAGE)
        profile = BioProfile(owner_id=_owner_id(user), username=payload.username)
        db.add(profile)
    elif payload.username is not None:
        profile.username = payload.username

    _apply_changes(profile, payload, plan)
    _flush_or_conflict(db)
    return profile


def _profile_for_write(db: Session, user: AuthenticatedUser) -> BioProfile | None:
    owner_id = _owner_id(user)
    # Lock the owner too so first saves serialize before a profile exists.
    db.execute(select(User.id).where(User.id == owner_id).with_for_update())
    return db.scalar(
        select(BioProfile).where(BioProfile.owner_id == owner_id).with_for_update()
    )


@bio_router.put("/profile", response_model=BioProfileOut)
def upsert_profile(
    payload: BioProfileUpdate,
    response: Response,
    db: Session = Depends(get_db),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> BioProfileOut:
    return _save_page(db, current_user, response, payload)


def _replace_blocks(
    db: Session, profile: BioProfile, current: list[BioBlock],
    desired: list[BioDocumentBlock],
) -> list[BioBlock]:
    existing = {block.id: block for block in current}
    retained_ids = [block.id for block in desired if block.id is not None]
    if len(set(retained_ids)) != len(retained_ids):
        raise HTTPException(status_code=422, detail="Block IDs must be unique.")
    if set(retained_ids) - existing.keys():
        raise HTTPException(status_code=404, detail=BLOCK_NOT_FOUND_MESSAGE)
    if sum(block.type == "social_icons" for block in desired) > 1:
        raise HTTPException(status_code=409, detail=SOCIAL_ROW_CONFLICT_MESSAGE)

    social_id = next((block.id for block in desired if block.type == "social_icons"), None)
    for block in current:
        if block.id not in retained_ids:
            db.delete(block)
        elif block.type == "social_icons" and block.id != social_id:
            # Release the partial unique index before creating the new social row.
            block.type = "divider"
    _flush_block(db)

    result = []
    for position, item in enumerate(desired):
        block = existing.get(item.id) if item.id is not None else None
        detached = (
            block is not None and block.type == item.type == "smart_link_ref"
            and block.short_link_id is None and item.short_link_id is None
            and not block.is_visible and not item.is_visible
        )
        if not detached:
            fields = _validate_or_422(
                type=item.type, title=item.title, url=item.url,
                short_link_id=item.short_link_id, payload=item.payload,
            )
            if fields.short_link_id is not None:
                _resolve_short_link(db, profile.owner_id, fields.short_link_id)
            if block is None:
                block = BioBlock(profile_id=profile.id)
                db.add(block)
            _store_block(block, fields)
        block.sort_order = position
        block.is_visible = item.is_visible
        result.append(block)
    _flush_block(db)
    return result


def _save_page(
    db: Session, user: AuthenticatedUser, response: Response,
    profile_update: BioProfileUpdate, document: BioDocumentSave | None = None,
) -> BioProfileOut:
    try:
        profile = _profile_for_write(db, user)
        creating = profile is None
        blocks = _page_blocks(db, profile.id, for_update=True) if profile else []
        if document is not None:
            version = _profile_out(profile, blocks).version if profile else None
            if document.version != version:
                raise HTTPException(
                    status_code=409,
                    detail="Your bio page changed elsewhere. Reload the saved version before continuing.",
                )

        profile = _write_profile(db, profile, profile_update, user)
        if document is not None and document.blocks is not None:
            blocks = _replace_blocks(db, profile, blocks, document.blocks)
        result = _profile_out(profile, blocks)
        db.commit()
    except HTTPException:
        db.rollback()
        raise
    except SQLAlchemyError as error:
        db.rollback()
        logger.exception("Failed to save the bio page")
        raise HTTPException(
            status_code=503, detail="Could not save your page. Please retry.",
        ) from error

    if creating:
        response.status_code = status.HTTP_201_CREATED
    return result


@bio_router.put("/document", response_model=BioProfileOut)
def save_document(
    payload: BioDocumentSave,
    response: Response,
    db: Session = Depends(get_db),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> BioProfileOut:
    return _save_page(db, current_user, response, payload.profile, payload)


@bio_router.get("/analytics", response_model=BioAnalyticsOut)
def get_bio_analytics(
    db: Session = Depends(get_db),
    current_user: AuthenticatedUser = Depends(get_current_user),
    from_date: date | None = Query(default=None, alias="from"),
    to_date: date | None = Query(default=None, alias="to"),
    include_bots: bool = Query(default=False),
) -> BioAnalyticsOut:
    """Recorded page engagement for the authenticated account's own profile."""
    dates = report_range(from_date, to_date)
    try:
        db.execute(text("SET LOCAL statement_timeout = '5s'"))
        return bio_report(db, _owner_id(current_user), dates, include_bots)
    except SQLAlchemyError:
        db.rollback()
        logger.exception("Failed to load bio analytics")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Could not load analytics. Please retry.",
        )


@bio_router.get("/analytics.csv", response_class=Response)
def download_bio_analytics(
    db: Session = Depends(get_db),
    current_user: AuthenticatedUser = Depends(get_current_user),
    from_date: date | None = Query(default=None, alias="from"),
    to_date: date | None = Query(default=None, alias="to"),
    include_bots: bool = Query(default=False),
) -> Response:
    report = get_bio_analytics(db, current_user, from_date, to_date, include_bots)
    return report_csv(report, "bio-analytics.csv")


class FormSubmissionOut(BaseModel):
    id: int
    email: str
    created_at: datetime


def _owned_form_block(db: Session, block_id: int, user: AuthenticatedUser) -> int:
    owned = db.scalar(
        select(BioBlock.id)
        .join(BioProfile, BioBlock.profile_id == BioProfile.id)
        .where(BioBlock.id == block_id, BioProfile.owner_id == _owner_id(user))
    )
    if owned is None:
        raise HTTPException(404, BLOCK_NOT_FOUND_MESSAGE)
    return owned


@bio_router.get("/forms/{block_id}/submissions", response_model=list[FormSubmissionOut])
def read_form_submissions(
    block_id: int,
    db: Session = Depends(get_db),
    current_user: AuthenticatedUser = Depends(get_current_user),
    after_id: int = Query(0, ge=0),
    limit: int = Query(25, ge=1, le=100),
) -> list[FormSubmissionOut]:
    owned = _owned_form_block(db, block_id, current_user)
    rows = db.scalars(
        select(BioFormSubmission)
        .where(BioFormSubmission.block_id == owned, BioFormSubmission.id > after_id)
        .order_by(BioFormSubmission.id)
        .limit(limit)
    )
    return [FormSubmissionOut(id=row.id, email=row.email, created_at=row.created_at) for row in rows]


@bio_router.delete("/forms/{block_id}/submissions/{submission_id}", status_code=204)
def delete_form_submission(
    block_id: int,
    submission_id: int,
    db: Session = Depends(get_db),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> Response:
    owned = _owned_form_block(db, block_id, current_user)
    row = db.scalar(
        select(BioFormSubmission).where(
            BioFormSubmission.block_id == owned, BioFormSubmission.id == submission_id
        )
    )
    if row is None:
        raise HTTPException(404, "Submission not found.")
    try:
        db.delete(row)
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        logger.exception("Could not delete bio form submission")
        raise HTTPException(503, "Could not delete the submission. Please retry.")
    return Response(status_code=204)
