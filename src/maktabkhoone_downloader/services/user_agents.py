"""Rotating realistic browser user agents.

Every HTTP request to maktabkhooneh.org and its CDN carries a rotated browser UA.
"""

from __future__ import annotations

import random
from collections import deque

USER_AGENTS: list[str] = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:141.0) Gecko/20100101 Firefox/141.0",
    "Mozilla/5.0 (X11; Ubuntu; Linux x86_64; rv:142.0) Gecko/20100101 Firefox/142.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10.15; rv:143.0) Gecko/20100101 Firefox/143.0",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:144.0) Gecko/20100101 Firefox/144.0",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/139.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/139.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.5 Safari/605.1.15",
]


class UserAgentRotator:
    """Hands out a different realistic user agent on every call."""

    def __init__(self, user_agents: list[str] | None = None) -> None:
        self._agents = list(user_agents or USER_AGENTS)
        if not self._agents:
            raise ValueError("at least one user agent is required")
        self._cycle: deque[str] = deque()
        self._last: str | None = None

    def next(self) -> str:
        if not self._cycle:
            batch = self._agents.copy()
            random.shuffle(batch)
            if len(batch) > 1 and batch[0] == self._last:
                other = random.randrange(1, len(batch))
                batch[0], batch[other] = batch[other], batch[0]
            self._cycle = deque(batch)
        ua = self._cycle.popleft()
        self._last = ua
        return ua
