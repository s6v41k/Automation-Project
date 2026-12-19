import os
import tempfile

# app.config reads these from os.environ at import time, so they must be set
# before anything under app/ is imported below. These are forced (not
# setdefault!) because the dev containers already have DATABASE_URL etc. set
# to the real MySQL instance — setdefault would silently keep that value, and
# the drop_all/create_all below would then wipe the real seeded database.
_tmp_dir = tempfile.mkdtemp()
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp_dir}/test.db"
os.environ["JWT_SECRET"] = "test-secret-that-is-at-least-32-bytes-long"
os.environ["INTERNAL_API_KEY"] = "test-internal-key"
os.environ["GRACE_PERIOD_DAYS"] = "5"

import pytest
from fastapi.testclient import TestClient

from app.database import Base, SessionLocal, engine
from app.main import app
from app.security import hash_password

assert engine.url.get_backend_name() == "sqlite", (
    f"refusing to run tests against a non-sqlite database ({engine.url!r}) — "
    "this fixture drops all tables before every test"
)


@pytest.fixture()
def db_session():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture()
def client(db_session):
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture()
def internal_headers():
    return {"x-internal-key": os.environ["INTERNAL_API_KEY"]}


@pytest.fixture(autouse=True)
def no_startup_migration(monkeypatch):
    # The fixtures above build the schema with create_all; running Alembic on every
    # TestClient start would only slow the suite down. tests/test_migrations.py
    # exercises the real thing.
    monkeypatch.setattr("app.main.upgrade_database", lambda: None)


@pytest.fixture(autouse=True)
def no_real_email(monkeypatch):
    # None of the auth flows should try to reach a real SMTP server in tests.
    # Returned as a Mock (not just a no-op) so tests can assert on calls.
    from unittest.mock import MagicMock

    mock = MagicMock()
    monkeypatch.setattr("app.email.send_email", mock)
    return mock


@pytest.fixture(autouse=True)
def reset_rate_limits(monkeypatch):
    from app import rate_limit

    # The dev container has REDIS_URL set; tests count in memory unless a test plugs in a fake Redis.
    monkeypatch.setattr(rate_limit, "_redis", None)
    rate_limit._attempts.clear()
    yield
    rate_limit._attempts.clear()


@pytest.fixture()
def logged_in_user(client, make_user, db_session, latest_auth_token):
    """Create a verified user and drive the real login+OTP flow, returning
    (user, headers) — for tests of endpoints behind get_current_user."""
    from app.models import AuthTokenPurpose

    def _make(**overrides):
        user = make_user(**overrides)
        client.post("/auth/login", json={"email": user.email, "password": "correct-password"})
        otp = latest_auth_token(db_session, AuthTokenPurpose.login_otp)
        resp = client.post("/auth/verify-otp", json={"email": user.email, "code": otp.token})
        token = resp.json()["access_token"]
        return user, {"Authorization": f"Bearer {token}"}

    return _make


@pytest.fixture()
def latest_auth_token():
    from app.models import AuthToken

    def _get(db_session, purpose):
        # db_session may still be holding the read snapshot from whatever it
        # last queried — commit() ends that so this actually sees the token
        # the API call (on its own session) just wrote. See test_internal.py
        # for the same gotcha the hard way.
        db_session.commit()
        return (
            db_session.query(AuthToken)
            .filter(AuthToken.purpose == purpose)
            .order_by(AuthToken.id.desc())
            .first()
        )

    return _get


@pytest.fixture()
def make_user(db_session):
    from app.models import User

    counter = {"n": 0}

    def _make(**overrides):
        counter["n"] += 1
        defaults = {
            "email": f"user{counter['n']}@example.com",
            "password_hash": hash_password("correct-password"),
            "product": "pro",
            "start_date": None,
            "end_date": None,
            "active": True,
        }
        defaults.update(overrides)
        user = User(**defaults)
        db_session.add(user)
        db_session.commit()
        db_session.refresh(user)
        return user

    return _make
