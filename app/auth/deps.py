"""FastAPI dependencies that resolve the caller."""

from __future__ import annotations

import logging
import uuid

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.auth.jwks import JwksCache
from app.auth.tokens import AuthenticatedUser, TokenVerificationError, verify_token
from app.config import get_env
from app.database import get_db
from app.models import User

logger = logging.getLogger(__name__)

#: Returned for every authentication failure, so a caller cannot tell a
#: missing token from an expired one or from a forged one.
INVALID_TOKEN_MESSAGE = "Authentication required."

_jwks_cache: JwksCache | None = None


def get_jwks_cache() -> JwksCache:
    """Return the shared key cache, built from the configured settings."""
    global _jwks_cache

    url = get_env.AUTH_JWKS_URL

    if not url:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication is not configured.",
        )

    if _jwks_cache is None or _jwks_cache.url != url:
        _jwks_cache = JwksCache(url)

    return _jwks_cache


def reset_jwks_cache() -> None:
    """Drop the cached key set. Used by tests."""
    global _jwks_cache
    _jwks_cache = None


def bearer_token(request: Request) -> str:
    """Return the bearer token of a request."""
    header = request.headers.get("authorization", "")

    scheme, _, token = header.partition(" ")

    if scheme.lower() != "bearer" or not token.strip():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=INVALID_TOKEN_MESSAGE,
            headers={"WWW-Authenticate": "Bearer"},
        )

    return token.strip()


def get_current_user(
    request: Request,
    db: Session = Depends(get_db),
) -> AuthenticatedUser:
    """Resolve the authenticated creator behind a request.

    The identity lives in the auth server. A local row mirrors the parts
    the product needs, so a foreign key can point at it.
    """
    token = bearer_token(request)

    try:
        identity = verify_token(
            token,
            get_jwks_cache(),
            issuer=get_env.AUTH_ISSUER or "",
            audience=get_env.AUTH_AUDIENCE or "",
        )
    except TokenVerificationError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=INVALID_TOKEN_MESSAGE,
            headers={"WWW-Authenticate": "Bearer"},
        )

    return _sync_user(db, identity)


def _sync_user(db: Session, identity: AuthenticatedUser) -> AuthenticatedUser:
    """Create or refresh the local mirror of an authenticated identity."""
    user = db.scalar(select(User).where(User.auth_user_id == identity.id))

    if user is None:
        user = User(
            id=uuid.uuid4(),
            auth_user_id=identity.id,
            email=identity.email,
            display_name=identity.display_name,
            status="active",
            plan="free",
            email_verified=identity.email_verified,
        )

        db.add(user)

        try:
            db.commit()
        except IntegrityError:
            # Another request created the same account first.
            db.rollback()
            user = db.scalar(select(User).where(User.auth_user_id == identity.id))
        except SQLAlchemyError:
            db.rollback()
            logger.exception("Could not store the account")
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Could not resolve the account.",
            )

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Could not resolve the account.",
        )

    if not user.email_verified and identity.email_verified:
        user.email_verified = True

        try:
            db.commit()
        except SQLAlchemyError:
            db.rollback()

    return AuthenticatedUser(
        id=str(user.id),
        email=user.email,
        email_verified=user.email_verified,
        display_name=user.display_name,
    )
