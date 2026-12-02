import time

from fastapi import HTTPException, status

# Per-process in-memory rate limiting: {key: [timestamps]}. Good enough for a
# single-container dev deployment; a multi-worker/multi-instance setup would
# need a shared store (Redis) instead.
_attempts: dict[str, list[float]] = {}


def check_rate_limit(key: str, max_attempts: int, window_seconds: int) -> None:
    now = time.monotonic()
    cutoff = now - window_seconds
    timestamps = [t for t in _attempts.get(key, []) if t > cutoff]

    if len(timestamps) >= max_attempts:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many attempts. Try again later.",
        )

    timestamps.append(now)
    _attempts[key] = timestamps
