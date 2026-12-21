"""Tries at `POST /api/device/enroll` per client IP (QR_ENROLLMENT_SPEC §4.2, P-8): a sliding
window in process memory, enough for routers' single server process (KNOWN_LIMITATIONS)."""

import time
from collections import defaultdict, deque
from collections.abc import Callable


class EnrollLimiter:
    def __init__(
        self, limit: int = 10, window_s: float = 60.0, clock: Callable[[], float] = time.monotonic
    ) -> None:
        self.limit = limit
        self.window_s = window_s
        self.clock = clock
        self.tries: dict[str, deque[float]] = defaultdict(deque)

    def allow(self, ip: str) -> bool:
        """Counts a try; False once the IP had `limit` tries within the window."""
        now = self.clock()
        tries = self.tries[ip]
        while tries and now - tries[0] >= self.window_s:
            tries.popleft()
        if len(tries) >= self.limit:
            return False
        tries.append(now)
        if len(self.tries) > 10_000:  # forget idle IPs so the map can't grow without bound
            for key in [k for k, v in self.tries.items() if not v]:
                del self.tries[key]
        return True


enroll_limiter = EnrollLimiter()
