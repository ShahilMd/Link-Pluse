"""Caching of the auth server's JSON Web Key Set.

The keys change rarely, so they are cached in memory. A token signed with an
unknown key id triggers one refresh, which is what happens after a key
rotation.
"""

from __future__ import annotations

import json
import logging
import threading
import time

import httpx
import jwt
from jwt.algorithms import ECAlgorithm, OKPAlgorithm, RSAAlgorithm

logger = logging.getLogger(__name__)

#: Signing algorithms this service accepts. Anything else is rejected
#: before a key is even looked up.
ALLOWED_ALGORITHMS = frozenset(
    {
        "RS256",
        "RS384",
        "RS512",
        "PS256",
        "PS384",
        "PS512",
        "ES256",
        "ES384",
        "ES512",
        "EdDSA",
    }
)

#: Seconds a fetched key set is reused before it is refreshed.
DEFAULT_CACHE_SECONDS = 3600

#: Minimum seconds between two refreshes caused by an unknown key id.
MIN_REFRESH_INTERVAL = 10


class JwksError(Exception):
    """The key set could not be fetched or does not contain the key."""


def _key_from_jwk(jwk: dict) -> object:
    """Convert a JSON Web Key into a key object PyJWT can verify with."""
    kty = jwk.get("kty")

    if kty == "RSA":
        return RSAAlgorithm.from_jwk(json.dumps(jwk))

    if kty == "EC":
        return ECAlgorithm.from_jwk(json.dumps(jwk))

    if kty == "OKP":
        return OKPAlgorithm.from_jwk(json.dumps(jwk))

    raise JwksError(f"Unsupported key type: {kty}")


class JwksCache:
    """Fetches and caches the signing keys of the auth server."""

    def __init__(
        self,
        url: str,
        *,
        timeout_seconds: float = 5.0,
        cache_seconds: int = DEFAULT_CACHE_SECONDS,
    ) -> None:
        self.url = url
        self.timeout_seconds = timeout_seconds
        self.cache_seconds = cache_seconds

        self._keys: dict[str, object] = {}
        self._fetched_at: float = 0.0
        self._last_forced_refresh: float = 0.0
        self._lock = threading.Lock()

    def _fetch(self) -> dict[str, object]:
        try:
            response = httpx.get(self.url, timeout=self.timeout_seconds)
            response.raise_for_status()
            payload = response.json()
        except (httpx.HTTPError, ValueError) as error:
            raise JwksError(f"Could not fetch the key set: {error}") from error

        keys = payload.get("keys") if isinstance(payload, dict) else None

        if not keys:
            raise JwksError("The key set is empty.")

        resolved: dict[str, object] = {}

        for jwk in keys:
            kid = jwk.get("kid")

            if not kid:
                continue

            try:
                resolved[kid] = _key_from_jwk(jwk)
            except JwksError:
                logger.warning("Skipping an unsupported key in the key set")

        if not resolved:
            raise JwksError("The key set contains no usable keys.")

        return resolved

    def _refresh(self, *, force: bool = False) -> None:
        now = time.monotonic()

        with self._lock:
            if not force and self._keys and (now - self._fetched_at) < self.cache_seconds:
                return

            # A forced refresh is throttled so a flood of tokens with an
            # unknown key id cannot turn into a flood of requests to the
            # auth server. The first one is always allowed.
            if force and (now - self._last_forced_refresh) < MIN_REFRESH_INTERVAL:
                raise JwksError("The key set was refreshed too recently.")

            keys = self._fetch()

            self._keys = keys
            self._fetched_at = now

            if force:
                self._last_forced_refresh = now

    def get_signing_key(self, kid: str | None) -> object:
        """Return the key that signed a token.

        A key id that is not cached triggers one refresh, which is the
        expected path right after a key rotation.
        """
        self._refresh()

        with self._lock:
            if kid and kid in self._keys:
                return self._keys[kid]

        self._refresh(force=True)

        with self._lock:
            if kid and kid in self._keys:
                return self._keys[kid]

        raise JwksError(f"Unknown key id: {kid}")

    def reset(self) -> None:
        """Clear the cache. Used by tests."""
        with self._lock:
            self._keys = {}
            self._fetched_at = 0.0
            self._last_forced_refresh = 0.0


__all__ = [
    "ALLOWED_ALGORITHMS",
    "JwksCache",
    "JwksError",
    "jwt",
]
