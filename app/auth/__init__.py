"""Authentication for the LinkPulse resource API.

Identity is owned by Better Auth, which runs in the web application. This
module verifies the JWT that Better Auth issues, using the public keys the
auth server publishes on its JWKS endpoint. No password or session is ever
handled here.
"""

from app.auth.deps import get_current_user
from app.auth.tokens import AuthenticatedUser, TokenVerificationError, verify_token

__all__ = [
    "AuthenticatedUser",
    "TokenVerificationError",
    "get_current_user",
    "verify_token",
]
