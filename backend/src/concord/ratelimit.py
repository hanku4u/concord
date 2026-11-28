"""In-memory sliding-window rate limits (AUTH-14; ADR 0020 A8a, A8b, A8e, A8f; `02` P33 to P37, P51).

Counters live in the single backend process (ARCH-2) and may reset on restart (A8e). An attempt is counted only when
it is admitted; an attempt the limit refuses is not, so a window always drains (P33, P34). Each domain holds at most
``cap`` keys: drained keys are pruned, and at the cap the key with the oldest last attempt is evicted and logged
(P51; cap and eviction delegated, DOC-2). One lock serializes every check-then-admit, so endpoints may call in from
worker threads.
"""

from __future__ import annotations

import logging
import math
import threading
from collections import OrderedDict, deque
from datetime import datetime, timedelta

from pydantic_core import PydanticCustomError

from concord import inputs
from concord.clock import Clock
from concord.config import RateLimitsConfig
from concord.errors import DomainError

log = logging.getLogger("concord.ratelimit")

DEFAULT_CAP = 100_000
MALFORMED_USERNAME_KEY = "\x00malformed"  # no account can hold a malformed username, so they share one counter


class Window:
    def __init__(self, domain: str, limit: int, period: timedelta, clock: Clock, *, cap: int = DEFAULT_CAP) -> None:
        self.domain, self.limit, self.period, self.clock, self.cap = domain, limit, period, clock, cap
        self._keys: OrderedDict[str, deque[datetime]] = OrderedDict()  # ordered by last admitted attempt
        self._evictions = 0

    def __len__(self) -> int:
        return len(self._keys)

    def _live(self, key: str, now: datetime) -> deque[datetime] | None:
        times = self._keys.get(key)
        if times is None:
            return None
        while times and times[0] + self.period <= now:
            times.popleft()
        if not times:
            del self._keys[key]
            return None
        return times

    def retry_after(self, key: str) -> int | None:
        """Seconds until ``key`` may try again, or None if it is under the limit now."""
        now = self.clock.now()
        times = self._live(key, now)
        if times is None or len(times) < self.limit:
            return None
        return max(1, math.ceil((times[0] + self.period - now).total_seconds()))

    def admit(self, key: str) -> None:
        now = self.clock.now()
        times = self._live(key, now)
        if times is None:
            self._prune(now)
            if len(self._keys) >= self.cap:
                self._keys.popitem(last=False)
                self._evictions += 1
                # Log the 1st, 2nd, 4th, 8th … eviction, so a flood cannot flood the log.
                if self._evictions & (self._evictions - 1) == 0:
                    log.warning("rate-limit table for %s is at its cap of %d keys; evicted the oldest (%d so far)",
                                self.domain, self.cap, self._evictions)
            times = self._keys[key] = deque()
        times.append(now)
        self._keys.move_to_end(key)

    def _prune(self, now: datetime) -> None:
        while self._keys:
            key = next(iter(self._keys))
            if self._keys[key][-1] + self.period > now:
                break  # ordered by last attempt: every later key is still live
            del self._keys[key]


def refused(seconds: int, name: str = "RateLimited") -> DomainError:
    return DomainError.named(name, headers={"Retry-After": str(seconds)})


def username_key(value: str) -> str:
    try:
        return inputs.username(value)
    except PydanticCustomError:  # every malformed or reserved input shares one counter
        return MALFORMED_USERNAME_KEY


class RateLimits:
    """The independent domains (P36). Invitation issuance and conversation start are `01`'s; their windows live here."""

    def __init__(self, config: RateLimitsConfig, clock: Clock, *, cap: int = DEFAULT_CAP) -> None:
        hour, quarter = timedelta(hours=1), timedelta(minutes=15)

        def window(domain: str, limit: int, period: timedelta) -> Window:
            return Window(domain, limit, period, clock, cap=cap)

        self.registration_source = window("registration_source", config.registration_per_source, hour)
        self.sign_in_source = window("sign_in_source", config.sign_in_per_source, quarter)
        self.sign_in_username = window("sign_in_username", config.sign_in_per_username, quarter)
        self.acceptance_source = window("acceptance_source", config.invitation_acceptance_per_source, quarter)
        self.acceptance_account = window("acceptance_account", config.invitation_acceptance_per_account, quarter)
        self.issuance_account = window("issuance_account", config.invitation_issuance_per_account, hour)
        self._lock = threading.Lock()
        self.conversation_start_account = window("conversation_start", config.conversation_start_per_account, hour)

    def _gate(self, *pairs: tuple[Window, str], name: str = "RateLimited") -> None:
        """Refuse if any window is at its limit; otherwise count the attempt in every one."""
        with self._lock:
            blocked = [s for s in (w.retry_after(k) for w, k in pairs) if s is not None]
            if blocked:
                raise refused(max(blocked), name)
            for w, k in pairs:
                w.admit(k)

    def registration(self, source: str) -> None:
        self._gate((self.registration_source, source))

    def sign_in(self, source: str, username: str) -> None:
        self._gate((self.sign_in_source, source), (self.sign_in_username, username_key(username)))

    def password_reentry(self, username: str) -> None:
        """Current-password re-entry counts against the username's sign-in limit only (ADR 0021; P33)."""
        self._gate((self.sign_in_username, username_key(username)))

    def invitation_acceptance(self, source: str, account_id: str) -> None:
        self._gate((self.acceptance_source, source), (self.acceptance_account, account_id))

    def invitation_issuance(self, account_id: str) -> None:
        self._gate((self.issuance_account, account_id), name="InvitationIssuanceLimitReached")  # `01` Q7i

    def conversation_start(self, account_id: str) -> None:
        self._gate((self.conversation_start_account, account_id))
