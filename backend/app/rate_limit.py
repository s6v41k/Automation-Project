import time

from fastapi import HTTPException, status

# Per-process in-memory rate limiting: {key: [timestamps]}. Good enough for a
# single-container dev deployment; a multi-worker/multi-instance setup would
# need a shared store (Redis) instead.
_attempts: dict[str, list[float]] = {}


def _recent(key: str, window_seconds: int) -> list[float]:
    cutoff = time.monotonic() - window_seconds
    recent = [t for t in _attempts.get(key, []) if t > cutoff]
    _attempts[key] = recent
    return recent


def ensure_not_limited(key: str, max_attempts: int, window_seconds: int) -> None:
    """Raise 429 if the key is already at its limit. Doesn't count this call —
    pair with record_attempt() for limits that should only count failures
    (login, OTP), so legitimate repeat logins aren't locked out."""
    if len(_recent(key, window_seconds)) >= max_attempts:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many attempts. Try again later.",
        )


def record_attempt(key: str, window_seconds: int) -> None:
    _recent(key, window_seconds).append(time.monotonic())


def clear_attempts(key: str) -> None:
    _attempts.pop(key, None)


def check_rate_limit(key: str, max_attempts: int, window_seconds: int) -> None:
    """Counts every call, success or not (registration, emails sent)."""
    ensure_not_limited(key, max_attempts, window_seconds)
    record_attempt(key, window_seconds)
