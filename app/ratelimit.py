"""A small in-process rate limiter.

This is intentionally simple and per process. It protects the public
endpoints from casual abuse. Before the service runs on more than one
instance, the counters must move to a shared store so the limits stay
consistent across replicas (PRD FR-17).
"""

from __future__ import annotations

import threading
import time
from collections import defaultdict, deque


class SlidingWindowLimiter:
    """Counts events per key inside a rolling time window."""

    def __init__(self, limit: int, window_seconds: int) -> None:
        self.limit = limit
        self.window_seconds = window_seconds
        self._events: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def allow(self, key: str) -> bool:
        """Return True when the key is still inside its allowance."""
        now = time.monotonic()
        cutoff = now - self.window_seconds

        with self._lock:
            events = self._events[key]

            while events and events[0] < cutoff:
                events.popleft()

            if len(events) >= self.limit:
                return False

            events.append(now)

            return True

    def reset(self) -> None:
        """Clear every counter. Used by tests."""
        with self._lock:
            self._events.clear()


#: Limits for the public endpoints. These are the defaults from
#: docs/API_SPEC.md section 8 and are revisited before public launch.
BEACON_LIMITER = SlidingWindowLimiter(limit=60, window_seconds=60)
REDIRECT_LIMITER = SlidingWindowLimiter(limit=120, window_seconds=60)
#: Bio page views and block taps share one bucket per visitor, so one open
#: page cannot flood the event table.
BIO_EVENT_LIMITER = SlidingWindowLimiter(limit=60, window_seconds=60)
