"""Coordinate provider cooldowns and quota exhaustion across a run's workers."""

import math
import re
import sys
import time
from concurrent.futures import CancelledError
from email.utils import parsedate_to_datetime
from threading import Condition


def _seconds(value: str, *, reset=False) -> float | None:
    try:
        seconds = float(value)
        if reset and seconds >= 1_000_000_000:
            seconds -= time.time()  # Some compatible endpoints use a Unix reset timestamp.
    except ValueError:
        # Groq reset headers use durations such as 2m59.56s.
        parts = re.fullmatch(r"(?:(\d+)d)?(?:(\d+)h)?(?:(\d+)m)?(?:(\d+(?:\.\d+)?)s)?(?:(\d+)ms)?", value)
        if parts and value:
            seconds = sum(float(n or 0) * scale for n, scale in zip(parts.groups(), (86400, 3600, 60, 1, .001)))
        else:
            try:
                seconds = parsedate_to_datetime(value).timestamp() - time.time()
            except (ValueError, TypeError, OverflowError, OSError):
                return None
    return max(0.0, seconds) if math.isfinite(seconds) else None


class RateLimiter:
    def __init__(self):
        self.condition = Condition()
        self.deadline = 0.0
        self.daily_quota = False
        self.cancelled = False

    def wait(self) -> bool:
        with self.condition:
            while not self.cancelled and not self.daily_quota:
                remaining = self.deadline - time.monotonic()
                if remaining <= 0:
                    return True
                self.condition.wait(min(remaining, 86400))
            if self.cancelled:
                raise CancelledError()
            return False

    def cancel(self):
        with self.condition:
            self.cancelled = True
            self.condition.notify_all()

    def limited(self, headers, body, *, groq: bool) -> bool:
        error = body.get("error") if isinstance(body, dict) else None
        error = error if isinstance(error, dict) else {}
        message = error.get("message", "")
        daily_subject = r"(?:requests? per day|tokens? per day|daily (?:request |token )?(?:quota|limit)|TPD|RPD)"
        daily = (error.get("code") in ("daily_quota_exceeded", "daily_limit_exceeded")
                 or isinstance(message, str) and re.search(
                     rf"\bon {daily_subject}\b|\b{daily_subject}\b[^.\n]{{0,50}}\b(?:reached|exceeded|exhausted)\b|"
                     rf"\b(?:reached|exceeded|exhausted)\s+(?:(?:your|the)\s+)?{daily_subject}\b", message, re.I)
                 or groq and headers.get("x-ratelimit-remaining-requests") == "0")
        with self.condition:
            if daily:
                if not self.daily_quota:
                    print("daily quota exhausted, stopping API calls; remaining applications use offline drafts",
                          file=sys.stderr, flush=True)
                self.daily_quota = True
            elif not self.daily_quota:
                waits = [_seconds(headers.get("retry-after", "")),
                         _seconds(headers.get("x-ratelimit-reset", ""), reset=True)]
                for key in ("requests", "tokens"):
                    remaining = headers.get(f"x-ratelimit-remaining-{key}")
                    # Positive daily request capacity is unrelated to a TPM cooldown.
                    if remaining in (None, "0") or key == "tokens":
                        waits.append(_seconds(headers.get(f"x-ratelimit-reset-{key}", ""), reset=True))
                delay = max((n for n in waits if n is not None), default=1.0)
                now = time.monotonic()
                self.deadline = max(self.deadline, now + delay)
                print(f"rate limited, waiting {math.ceil(self.deadline - now)} s",
                      file=sys.stderr, flush=True)
            self.condition.notify_all()
            return self.daily_quota
