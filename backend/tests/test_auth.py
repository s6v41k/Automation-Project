from app.models import AuthTokenPurpose, User
from app.security import verify_password


def test_register_creates_unverified_user_and_sends_token(client, db_session, latest_auth_token):
    resp = client.post("/auth/register", json={"email": "new@example.com", "password": "s3cret!"})

    assert resp.status_code == 201
    token = latest_auth_token(db_session, AuthTokenPurpose.verify_email)
    assert token is not None
    assert not token.used


def test_register_rejects_duplicate_email(client, make_user):
    make_user(email="dupe@example.com")

    resp = client.post("/auth/register", json={"email": "dupe@example.com", "password": "whatever"})

    assert resp.status_code == 409


def test_login_blocked_until_email_verified(client, db_session, latest_auth_token):
    client.post("/auth/register", json={"email": "pending@example.com", "password": "s3cret!"})

    resp = client.post("/auth/login", json={"email": "pending@example.com", "password": "s3cret!"})

    assert resp.status_code == 403


def test_verify_email_then_login_sends_otp(client, db_session, latest_auth_token):
    client.post("/auth/register", json={"email": "verifyme@example.com", "password": "s3cret!"})
    verify_token = latest_auth_token(db_session, AuthTokenPurpose.verify_email)

    verify_resp = client.post("/auth/verify-email", json={"token": verify_token.token})
    assert verify_resp.status_code == 200

    login_resp = client.post("/auth/login", json={"email": "verifyme@example.com", "password": "s3cret!"})
    assert login_resp.status_code == 200
    assert login_resp.json() == {"otp_required": True}

    otp = latest_auth_token(db_session, AuthTokenPurpose.login_otp)
    assert otp is not None
    assert len(otp.token) == 6


def test_verify_email_rejects_unknown_token(client):
    resp = client.post("/auth/verify-email", json={"token": "not-a-real-token"})

    assert resp.status_code == 400


def test_login_wrong_password(client, make_user):
    make_user(email="alice@example.com")

    resp = client.post("/auth/login", json={"email": "alice@example.com", "password": "wrong-password"})

    assert resp.status_code == 401


def test_login_unknown_email(client):
    resp = client.post("/auth/login", json={"email": "ghost@example.com", "password": "whatever"})

    assert resp.status_code == 401


def test_login_inactive_account_rejected(client, make_user):
    make_user(email="lapsed@example.com", active=False)

    resp = client.post("/auth/login", json={"email": "lapsed@example.com", "password": "correct-password"})

    assert resp.status_code == 401


def test_full_login_flow_issues_access_token(client, make_user, db_session, latest_auth_token):
    make_user(email="bob@example.com", product="starter")

    login_resp = client.post("/auth/login", json={"email": "bob@example.com", "password": "correct-password"})
    assert login_resp.status_code == 200

    otp = latest_auth_token(db_session, AuthTokenPurpose.login_otp)
    otp_resp = client.post("/auth/verify-otp", json={"email": "bob@example.com", "code": otp.token})
    assert otp_resp.status_code == 200
    token = otp_resp.json()["access_token"]

    me_resp = client.get("/me", headers={"Authorization": f"Bearer {token}"})
    assert me_resp.status_code == 200
    assert me_resp.json()["email"] == "bob@example.com"
    assert me_resp.json()["product"] == "starter"


def test_verify_otp_rejects_wrong_code(client, make_user):
    make_user(email="carol@example.com")
    client.post("/auth/login", json={"email": "carol@example.com", "password": "correct-password"})

    resp = client.post("/auth/verify-otp", json={"email": "carol@example.com", "code": "000000"})

    assert resp.status_code == 401


def test_verify_otp_cannot_be_reused(client, make_user, db_session, latest_auth_token):
    make_user(email="dave@example.com")
    client.post("/auth/login", json={"email": "dave@example.com", "password": "correct-password"})
    otp = latest_auth_token(db_session, AuthTokenPurpose.login_otp)

    first = client.post("/auth/verify-otp", json={"email": "dave@example.com", "code": otp.token})
    assert first.status_code == 200

    second = client.post("/auth/verify-otp", json={"email": "dave@example.com", "code": otp.token})
    assert second.status_code == 401


def test_me_requires_token(client):
    resp = client.get("/me")

    assert resp.status_code == 403


def test_me_rejects_garbage_token(client):
    resp = client.get("/me", headers={"Authorization": "Bearer not-a-real-token"})

    assert resp.status_code == 401


def test_request_password_reset_is_silent_for_unknown_email(client):
    resp = client.post("/auth/request-password-reset", json={"email": "ghost@example.com"})

    assert resp.status_code == 200


def test_password_reset_flow_changes_password(client, make_user, db_session, latest_auth_token):
    make_user(email="erin@example.com")

    client.post("/auth/request-password-reset", json={"email": "erin@example.com"})
    reset_token = latest_auth_token(db_session, AuthTokenPurpose.reset_password)

    resp = client.post(
        "/auth/reset-password", json={"token": reset_token.token, "new_password": "new-password-123"}
    )
    assert resp.status_code == 200

    db_session.commit()
    user = db_session.query(User).filter(User.email == "erin@example.com").one()
    assert verify_password("new-password-123", user.password_hash)


def test_reset_password_rejects_unknown_token(client):
    resp = client.post("/auth/reset-password", json={"token": "nope", "new_password": "whatever123"})

    assert resp.status_code == 400


def test_reset_token_cannot_be_reused(client, make_user, db_session, latest_auth_token):
    make_user(email="frank@example.com")
    client.post("/auth/request-password-reset", json={"email": "frank@example.com"})
    reset_token = latest_auth_token(db_session, AuthTokenPurpose.reset_password)

    first = client.post(
        "/auth/reset-password", json={"token": reset_token.token, "new_password": "first-password"}
    )
    assert first.status_code == 200

    second = client.post(
        "/auth/reset-password", json={"token": reset_token.token, "new_password": "second-password"}
    )
    assert second.status_code == 400


def test_resend_verification_issues_new_token(client, db_session, latest_auth_token):
    client.post("/auth/register", json={"email": "resend@example.com", "password": "s3cret!"})
    first_token = latest_auth_token(db_session, AuthTokenPurpose.verify_email)

    resp = client.post("/auth/resend-verification", json={"email": "resend@example.com"})
    assert resp.status_code == 200

    second_token = latest_auth_token(db_session, AuthTokenPurpose.verify_email)
    assert second_token.id != first_token.id
    assert not second_token.used


def test_resend_verification_silent_for_unknown_email(client):
    resp = client.post("/auth/resend-verification", json={"email": "ghost@example.com"})

    assert resp.status_code == 200


def test_resend_verification_noop_if_already_verified(client, make_user, db_session, latest_auth_token):
    make_user(email="already@example.com")

    resp = client.post("/auth/resend-verification", json={"email": "already@example.com"})

    assert resp.status_code == 200
    assert latest_auth_token(db_session, AuthTokenPurpose.verify_email) is None


def test_change_password_success(client, logged_in_user, db_session):
    user, headers = logged_in_user(email="changeme@example.com")

    resp = client.post(
        "/auth/change-password",
        json={"current_password": "correct-password", "new_password": "brand-new-password"},
        headers=headers,
    )

    assert resp.status_code == 200
    db_session.commit()
    db_session.refresh(user)
    assert verify_password("brand-new-password", user.password_hash)


def test_change_password_wrong_current_password(client, logged_in_user):
    _user, headers = logged_in_user(email="wrongcur@example.com")

    resp = client.post(
        "/auth/change-password",
        json={"current_password": "not-the-password", "new_password": "brand-new-password"},
        headers=headers,
    )

    assert resp.status_code == 401


def test_change_password_requires_auth(client):
    resp = client.post(
        "/auth/change-password", json={"current_password": "x", "new_password": "y12345678"}
    )

    assert resp.status_code == 403


def test_login_rate_limited_after_too_many_attempts(client, make_user):
    make_user(email="ratelimited@example.com")

    for _ in range(5):
        resp = client.post(
            "/auth/login", json={"email": "ratelimited@example.com", "password": "wrong"}
        )
        assert resp.status_code == 401

    resp = client.post("/auth/login", json={"email": "ratelimited@example.com", "password": "wrong"})
    assert resp.status_code == 429
