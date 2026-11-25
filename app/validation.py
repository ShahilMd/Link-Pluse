"""Destination and alias validation policies.

LinkPulse never fetches a submitted URL, so every rule here is a text
inspection of the URL itself. The policies exist to stop short links from
being used as an open redirector, a credential-leak vector, or a loopback
probe against the deployment host (PRD FR-03, FR-12).
"""

from __future__ import annotations

import ipaddress
from urllib.parse import urlsplit

ALLOWED_SCHEMES = frozenset({"http", "https"})

ALIAS_MIN_LENGTH = 3
ALIAS_MAX_LENGTH = 12
ALLOWED_ALIAS_CHARACTERS = frozenset(
    "abcdefghijklmnopqrstuvwxyz0123456789-"
)

#: Route names the application itself serves. A short code must never shadow
#: one of them, otherwise a link would collide with a system route.
RESERVED_CODES = frozenset(
    {
        "admin",
        "api",
        "app",
        "assets",
        "dashboard",
        "docs",
        "favicon",
        "health",
        "login",
        "logout",
        "opengraph",
        "pricing",
        "robots",
        "r",
        "settings",
        "signup",
        "sitemap",
        "static",
        "support",
        "u",
        "well-known",
    }
)

USERNAME_MIN_LENGTH = 3
USERNAME_MAX_LENGTH = 30
ALLOWED_USERNAME_CHARACTERS = frozenset(
    "abcdefghijklmnopqrstuvwxyz0123456789_."
)

#: Names a public page may never claim. The list starts with the route names
#: the application serves and adds the paths the product is expected to grow
#: into, so a page can never shadow a future system route (BIO_PAGES.md 2.1).
RESERVED_USERNAMES = RESERVED_CODES | frozenset(
    {
        "about",
        "analytics",
        "bio",
        "blog",
        "campaigns",
        "events",
        "help",
        "links",
        "mail",
        "me",
        "privacy",
        "status",
        "terms",
        "www",
    }
)

#: Host names that point back at LinkPulse itself. Linking to them would
#: create a redirect loop.
_LOOPBACK_HOSTNAMES = frozenset({"localhost", "localhost.localdomain"})


class InvalidDestination(ValueError):
    """The submitted destination URL violates the destination policy."""


class InvalidAlias(ValueError):
    """The submitted custom alias violates the alias policy."""


class InvalidUsername(ValueError):
    """The submitted page username violates the username policy."""


def _is_blocked_ip(hostname: str) -> bool:
    """Return True when the hostname is a literal IP address LinkPulse refuses.

    Only literal addresses are checked. Hostnames that resolve to private
    ranges are a DNS-rebinding concern, which cannot be defended here
    because the server never performs the lookup.
    """
    try:
        address = ipaddress.ip_address(hostname)
    except ValueError:
        return False

    return (
        address.is_private
        or address.is_loopback
        or address.is_link_local
        or address.is_reserved
        or address.is_multicast
        or address.is_unspecified
    )


def validate_destination(
    url: str,
    *,
    own_hosts: frozenset[str] | set[str] = frozenset(),
    max_length: int = 2048,
) -> str:
    """Validate a destination URL and return it in normalized form.

    Raises ``InvalidDestination`` with a human readable reason when the URL
    is not acceptable.
    """
    if not url or not url.strip():
        raise InvalidDestination("Destination URL must not be empty.")

    if len(url) > max_length:
        raise InvalidDestination(
            f"Destination URL must be {max_length} characters or fewer."
        )

    parts = urlsplit(url)

    if parts.scheme.lower() not in ALLOWED_SCHEMES:
        raise InvalidDestination(
            "Destination URL must use the http or https scheme."
        )

    if parts.username or parts.password or "@" in parts.netloc:
        raise InvalidDestination(
            "Destination URL must not contain embedded credentials."
        )

    try:
        hostname = (parts.hostname or "").lower()
    except ValueError as error:  # malformed IPv6 literal, invalid port, ...
        raise InvalidDestination("Destination URL has an invalid host.") from error

    if not hostname:
        raise InvalidDestination("Destination URL must include a host.")

    if hostname in _LOOPBACK_HOSTNAMES or _is_blocked_ip(hostname):
        raise InvalidDestination(
            "Destination URL must not point to a loopback or private address."
        )

    if hostname in own_hosts:
        raise InvalidDestination(
            "Destination URL must not point back to LinkPulse."
        )

    return url


def own_hosts_from_base_url(base_url: str | None) -> frozenset[str]:
    """Return the hosts that belong to LinkPulse itself.

    Used to reject destinations that would redirect back into the product
    and create a loop.
    """
    if not base_url:
        return frozenset()

    host = (urlsplit(base_url).hostname or "").lower()

    if not host:
        return frozenset()

    hosts = {host}

    if host.startswith("www."):
        hosts.add(host[4:])

    return frozenset(hosts)


def normalize_alias(alias: str) -> str:
    """Normalize and validate a custom alias.

    Aliases are lowercased so they have a single canonical form. The
    returned value is safe to store in the shared short-code namespace.
    """
    if not isinstance(alias, str):
        raise InvalidAlias("Alias must be a string.")

    normalized = alias.strip().lower()

    if not normalized:
        raise InvalidAlias("Alias must not be empty.")

    if not (ALIAS_MIN_LENGTH <= len(normalized) <= ALIAS_MAX_LENGTH):
        raise InvalidAlias(
            f"Alias must be between {ALIAS_MIN_LENGTH} and {ALIAS_MAX_LENGTH} characters."
        )

    if not set(normalized) <= ALLOWED_ALIAS_CHARACTERS:
        raise InvalidAlias(
            "Alias may only contain lowercase letters, digits and hyphens."
        )

    if normalized in RESERVED_CODES:
        raise InvalidAlias("That alias is reserved. Please choose another.")

    return normalized


def is_reserved_username(username: str) -> bool:
    """Return True when a username belongs to the product itself."""
    return username in RESERVED_USERNAMES


def normalize_username(username: str) -> str:
    """Normalize and validate a public page username.

    Usernames are case insensitive and stored lowercase, so a shared link
    has exactly one address regardless of how it was typed.
    """
    if not isinstance(username, str):
        raise InvalidUsername("Username must be a string.")

    normalized = username.strip().lower()

    if not normalized:
        raise InvalidUsername("Username must not be empty.")

    if not (USERNAME_MIN_LENGTH <= len(normalized) <= USERNAME_MAX_LENGTH):
        raise InvalidUsername(
            f"Username must be between {USERNAME_MIN_LENGTH} and "
            f"{USERNAME_MAX_LENGTH} characters."
        )

    if not set(normalized) <= ALLOWED_USERNAME_CHARACTERS:
        raise InvalidUsername(
            "Username may only contain lowercase letters, digits, "
            "underscores and dots."
        )

    if is_reserved_username(normalized):
        raise InvalidUsername("That username is reserved. Please choose another.")

    return normalized
