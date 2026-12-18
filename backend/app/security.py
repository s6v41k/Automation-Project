from datetime import UTC, datetime, timedelta

import bcrypt
import jwt
from fastapi import Header, HTTPException, status

from app.config import INTERNAL_API_KEY, JWT_ALGORITHM, JWT_EXPIRE_MINUTES, JWT_SECRET

MIN_PASSWORD_LENGTH = 8
# bcrypt only looks at the first 72 bytes — anything longer would silently be
# ignored, so a "different" long password could log in as another one.
MAX_PASSWORD_BYTES = 72

# Deliberately tiny — a real deployment would check against a breached-password
# list (e.g. an offline HIBP dump). This only stops the very worst offenders.
_COMMON_PASSWORDS = {
    "password", "password1", "password123", "12345678", "123456789", "1234567890",
    "qwertyui", "qwerty123", "iloveyou", "11111111", "abc12345", "letmein123",
    "welcome123", "admin1234", "loopcasts",
}  # fmt: skip


def validate_password_policy(password: str) -> str:
    if len(password) < MIN_PASSWORD_LENGTH:
        raise ValueError(f"Password must be at least {MIN_PASSWORD_LENGTH} characters long")
    if len(password.encode("utf-8")) > MAX_PASSWORD_BYTES:
        raise ValueError(f"Password must be at most {MAX_PASSWORD_BYTES} bytes long")
    if not password.strip():
        raise ValueError("Password must not be only whitespace")
    if password.lower() in _COMMON_PASSWORDS:
        raise ValueError("That password is too common — please choose another")
    return password


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("ascii")


# A real bcrypt hash of a throwaway string. Verified against when a login
# targets an unknown email, so "no such account" takes as long as "wrong
# password" and response timing can't be used to enumerate accounts.
_DUMMY_HASH = hash_password("not-a-real-password")


def verify_password(password: str, password_hash: str | None) -> bool:
    candidate = password.encode("utf-8")
    if len(candidate) > MAX_PASSWORD_BYTES:
        # bcrypt raises on over-long input, and no valid password can be this
        # long (the policy caps it) — so it can't match; don't turn it into a 500.
        return False
    ok = bcrypt.checkpw(candidate, (password_hash or _DUMMY_HASH).encode("ascii"))
    return ok and password_hash is not None


def _encode(payload: dict, *, minutes: int | None = None, days: int | None = None) -> str:
    delta = timedelta(minutes=minutes) if minutes is not None else timedelta(days=days)
    return jwt.encode({**payload, "exp": datetime.now(UTC) + delta}, JWT_SECRET, algorithm=JWT_ALGORITHM)


# The standard marker (RFC 6750) that a 401 is about the bearer token itself —
# the frontend uses it to tell "your session expired" from "wrong password".
BEARER_CHALLENGE = {"WWW-Authenticate": "Bearer"}


def invalid_token_error() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired token",
        headers=BEARER_CHALLENGE,
    )


def _decode(token: str, expected_type: str) -> dict:
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
    except jwt.PyJWTError as exc:
        raise invalid_token_error() from exc
    # Every token we sign is signed with the same key, so without this check an
    # unsubscribe link (long-lived, sent by email) would also work as a login.
    if payload.get("typ") != expected_type:
        raise invalid_token_error()
    return payload


def create_access_token(subject: str, token_version: int = 0) -> str:
    return _encode(
        {"sub": subject, "typ": "access", "tv": token_version}, minutes=JWT_EXPIRE_MINUTES
    )


def decode_access_token(token: str) -> tuple[str, int]:
    """Returns (user id, token_version). Callers must compare the version to
    the user's current one — bumping it logs the account out everywhere."""
    payload = _decode(token, "access")
    return payload["sub"], int(payload.get("tv", 0))


VIDEO_TOKEN_HOURS = 4


def create_video_token(user_id: int, lesson_id: int) -> str:
    """Short-lived pass for one lesson's video. A <video> tag can't send an
    Authorization header, so the player gets a URL that carries this instead."""
    return _encode(
        {"sub": str(user_id), "lid": lesson_id, "typ": "video"}, minutes=VIDEO_TOKEN_HOURS * 60
    )


def decode_video_token(token: str) -> tuple[int, int]:
    """Returns (user id, lesson id)."""
    payload = _decode(token, "video")
    return int(payload["sub"]), int(payload["lid"])


def create_unsubscribe_token(user_id: int) -> str:
    return _encode({"sub": str(user_id), "typ": "unsubscribe"}, days=730)


def decode_unsubscribe_token(token: str) -> int:
    return int(_decode(token, "unsubscribe")["sub"])


def require_internal_key(x_internal_key: str = Header(...)) -> None:
    if x_internal_key != INTERNAL_API_KEY:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Invalid internal API key")
