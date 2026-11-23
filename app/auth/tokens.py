"""Verification of the JWTs issued by the auth server."""

from __future__ import annotations

import logging
from dataclasses import dataclass

import jwt
from jwt import InvalidTokenError

from app.auth.jwks import ALLOWED_ALGORITHMS, JwksCache, JwksError

logger = logging.getLogger(__name__)


class TokenVerificationError(Exception):
    """The token could not be verified."""


@dataclass(frozen=True)
class AuthenticatedUser:
    """The identity behind a verified token."""

    id: str
    email: str
    email_verified: bool
    display_name: str | None = None


def _extract(claims: dict, key: str):
    """Read a claim from the payload or from the nested user object."""
    if key in claims:
        return claims[key]

    user = claims.get("user")

    if isinstance(user, dict):
        return user.get(key)

    return None


def verify_token(token: str, jwks: JwksCache, *, issuer: str, audience: str) -> AuthenticatedUser:
    """Verify a bearer token and return the identity it carries.

    Raises ``TokenVerificationError`` for every failure mode, so callers
    never leak the reason to the client.
    """
    try:
        header = jwt.get_unverified_header(token)
    except InvalidTokenError as error:
        raise TokenVerificationError("The token could not be read.") from error

    algorithm = header.get("alg")

    if algorithm not in ALLOWED_ALGORITHMS:
        raise TokenVerificationError("The token uses an unsupported algorithm.")

    try:
        key = jwks.get_signing_key(header.get("kid"))
    except JwksError as error:
        logger.warning("Could not resolve the signing key: %s", error)
        raise TokenVerificationError("The token could not be verified.") from error

    try:
        claims = jwt.decode(
            token,
            key=key,
            algorithms=[algorithm],
            audience=audience,
            issuer=issuer,
            options={"require": ["exp", "sub"]},
        )
    except InvalidTokenError as error:
        raise TokenVerificationError("The token could not be verified.") from error

    subject = _extract(claims, "sub")

    if not subject:
        raise TokenVerificationError("The token carries no subject.")

    email = _extract(claims, "email") or ""
    email_verified = bool(_extract(claims, "emailVerified"))
    display_name = _extract(claims, "name")

    return AuthenticatedUser(
        id=str(subject),
        email=str(email).lower(),
        email_verified=email_verified,
        display_name=display_name,
    )
