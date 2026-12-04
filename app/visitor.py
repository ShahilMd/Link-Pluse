"""Facts derived from a public request, without keeping what we parsed.

The raw user agent, the referrer URL and the IP address are inspected in
memory and never persisted (PRD NFR-01). These helpers are shared by the
redirect pipeline and the public bio page so both surfaces count traffic
the same way.
"""

from __future__ import annotations

from urllib.parse import urlsplit

from fastapi import Request


def referrer_host(referer: str | None) -> str | None:
    """Reduce a referrer header to its hostname only.

    Paths, query strings and credentials are dropped before storage
    (PRD NFR-01). Invalid referrers are recorded as unknown.
    """
    if not referer:
        return None

    try:
        host = urlsplit(referer).hostname
    except ValueError:
        return None

    return host.lower() if host else None


def country_from(request: Request) -> str | None:
    """Read the coarse country from the edge headers.

    The IP address itself is never read or stored (PRD NFR-01).
    """
    for header in ("cf-ipcountry", "x-vercel-ip-country", "x-country-code"):
        value = request.headers.get(header)

        if value and len(value) == 2 and value.isalpha():
            return value.upper()

    return None


def client_key(request: Request) -> str:
    """Return the key a rate limit is counted against."""
    client_host = request.headers.get("x-forwarded-for")

    if client_host:
        return client_host.split(",")[0].strip()

    return request.client.host if request.client else "unknown"
