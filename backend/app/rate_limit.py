"""Rate limiting. Attempts are kept in Redis when REDIS_URL is set (shared by every worker), otherwise in this process's memory (fine for one container in development).

If Redis stops answering, the limiter falls back to memory for that call instead of failing the request:
logins keep working and the limit is just per-process until Redis is back.
"""

import logging
import time
import uuid

from fastapi import HTTPException, status

from app.config import REDIS_URL

logger = logging.getLogger(__name__)

# {key: [timestamps]}, the in-memory store
_attempts: dict[str, list[float]] = {}


class _MemoryStore:
    def recent(self, key: str, window_seconds: int) -> int:
        cutoff = time.monotonic() - window_seconds
        recent = [t for t in _attempts.get(key, []) if t > cutoff]
        _attempts[key] = recent
        return len(recent)

    def add(self, key: str, window_seconds: int) -> None:
        self.recent(key, window_seconds)
        _attempts[key].append(time.monotonic())

    def clear(self, key: str) -> None:
        _attempts.pop(key, None)


class _RedisStore:
    """One sorted set per key, scored by time; members older than the window are dropped on every read."""

    def __init__(self, client):
        self.client = client

    @staticmethod
    def _name(key: str) -> str:
        return f"loopcasts:rl:{key}"

    def recent(self, key: str, window_seconds: int) -> int:
        name = self._name(key)
        pipe = self.client.pipeline()
        pipe.zremrangebyscore(name, 0, time.time() - window_seconds)
        pipe.zcard(name)
        return int(pipe.execute()[1])

    def add(self, key: str, window_seconds: int) -> None:
        name = self._name(key)
        pipe = self.client.pipeline()
        pipe.zadd(name, {f"{time.time()}:{uuid.uuid4().hex[:8]}": time.time()})
        pipe.expire(name, window_seconds)
        pipe.execute()

    def clear(self, key: str) -> None:
        self.client.delete(self._name(key))


_memory = _MemoryStore()


def _make_redis_store(url: str) -> _RedisStore | None:
    if not url:
        return None
    import redis

    return _RedisStore(redis.Redis.from_url(url, socket_connect_timeout=1, socket_timeout=1))


_redis = _make_redis_store(REDIS_URL)


def _run(action: str, *args):
    """Call the store method on Redis if there is one, on memory when there isn't or when Redis fails."""
    if _redis is not None:
        try:
            return getattr(_redis, action)(*args)
        except Exception:
            logger.warning("Redis rate limiter unavailable, using this process's memory for this call", exc_info=True)
    return getattr(_memory, action)(*args)


def ensure_not_limited(key: str, max_attempts: int, window_seconds: int) -> None:
    """Raise 429 if the key is already at its limit. Doesn't count this call —
    pair with record_attempt() for limits that should only count failures
    (login, OTP), so legitimate repeat logins aren't locked out."""
    if _run("recent", key, window_seconds) >= max_attempts:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many attempts. Try again later.",
        )


def record_attempt(key: str, window_seconds: int) -> None:
    _run("add", key, window_seconds)


def clear_attempts(key: str) -> None:
    _run("clear", key)


def check_rate_limit(key: str, max_attempts: int, window_seconds: int) -> None:
    """Counts every call, success or not (registration, emails sent)."""
    ensure_not_limited(key, max_attempts, window_seconds)
    record_attempt(key, window_seconds)
