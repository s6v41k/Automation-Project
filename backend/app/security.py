from datetime import UTC, datetime, timedelta

import jwt
from fastapi import Header, HTTPException, status
from passlib.context import CryptContext

from app.config import INTERNAL_API_KEY, JWT_ALGORITHM, JWT_EXPIRE_MINUTES, JWT_SECRET

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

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
    return pwd_context.hash(password)


# A real bcrypt hash of a throwaway string. Verified against when a login
# targets an unknown email, so "no such account" takes as long as "wrong
# password" and response timing can't be used to enumerate accounts.
_DUMMY_HASH = pwd_context.hash("not-a-real-password")


def verify_password(password: str, password_hash: str | None) -> bool:
    ok = pwd_context.verify(password, password_hash or _DUMMY_HASH)
    return ok and password_hash is not None


def _encode(payload: dict, *, minutes: int | None = None, days: int | None = None) -> str:
    delta = timedelta(minutes=minutes) if minutes is not None else timedelta(days=days)
    return jwt.encode({**payload, "exp": datetime.now(UTC) + delta}, JWT_SECRET, algorithm=JWT_ALGORITHM)


def _decode(token: str, expected_type: str) -> dict:
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
    except jwt.PyJWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired token"
        ) from exc
    # Every token we sign is signed with the same key, so without this check an
    # unsubscribe link (long-lived, sent by email) would also work as a login.
    if payload.get("typ") != expected_type:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired token")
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


def create_unsubscribe_token(user_id: int) -> str:
    return _encode({"sub": str(user_id), "typ": "unsubscribe"}, days=730)


def decode_unsubscribe_token(token: str) -> int:
    return int(_decode(token, "unsubscribe")["sub"])


def require_internal_key(x_internal_key: str = Header(...)) -> None:
    if x_internal_key != INTERNAL_API_KEY:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Invalid internal API key")
