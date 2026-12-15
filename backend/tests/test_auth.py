import smtplib

from app.config import TERMS_VERSION
from app.models import AuthToken, AuthTokenPurpose, User
from app.security import verify_password

STRONG = "s3cret-passw0rd"


def _register(client, email="new@example.com", password=STRONG, accept_terms=True):
    return client.post(
        "/auth/register", json={"email": email, "password": password, "accept_terms": accept_terms}
    )


def _count_tokens(db_session, purpose):
    db_session.commit()
    return db_session.query(AuthToken).filter(AuthToken.purpose == purpose).count()


# -- registration ----------------------------------------------------------------------


def test_register_creates_unverified_user_and_records_consent(client, db_session, latest_auth_token):
    resp = _register(client, "new@example.com")

    assert resp.status_code == 201
    token = latest_auth_token(db_session, AuthTokenPurpose.verify_email)
    assert token is not None and not token.used
    user = db_session.query(User).filter(User.email == "new@example.com").one()
    assert user.email_verified is False
    assert user.terms_accepted_at is not None
    assert user.terms_version == TERMS_VERSION


def test_register_requires_accepting_terms(client, db_session):
    assert _register(client, accept_terms=False).status_code == 422
    missing = client.post("/auth/register", json={"email": "x@example.com", "password": STRONG})
    assert missing.status_code == 422
    db_session.commit()
    assert db_session.query(User).count() == 0


def test_register_normalises_email_case(client, db_session):
    _register(client, "  MiXed.Case@Example.COM ")

    db_session.commit()
    assert db_session.query(User).filter(User.email == "mixed.case@example.com").count() == 1


def test_register_rejects_weak_passwords(client):
    assert _register(client, "a@example.com", "short1").status_code == 422
    assert _register(client, "b@example.com", "password123").status_code == 422
    assert _register(client, "c@example.com", "        ").status_code == 422
    assert _register(client, "d@example.com", "x" * 73).status_code == 422
    assert _register(client, "same@example.com", "same@example.com").status_code == 422


def test_register_existing_verified_email_does_not_reveal_it(client, make_user, db_session, no_real_email):
    make_user(email="taken@example.com")
    db_session.commit()
    before = db_session.query(User).count()
    no_real_email.reset_mock()

    resp = _register(client, "taken@example.com")

    # Same response as a fresh signup...
    assert resp.status_code == 201
    assert resp.json() == {"status": "ok"}
    db_session.commit()
    assert db_session.query(User).count() == before
    # ...but the real owner is told by email.
    no_real_email.assert_called_once()
    assert no_real_email.call_args.args[0] == "taken@example.com"
    assert "already" in no_real_email.call_args.args[1].lower()


def test_register_existing_unverified_email_gets_fresh_link(client, db_session, latest_auth_token):
    _register(client, "again@example.com")
    first = latest_auth_token(db_session, AuthTokenPurpose.verify_email)
    first_value = first.token

    resp = _register(client, "again@example.com")

    assert resp.status_code == 201
    second = latest_auth_token(db_session, AuthTokenPurpose.verify_email)
    assert second.token != first_value
    # The old link is dead: only the newest one works.
    assert client.post("/auth/verify-email", json={"token": first_value}).status_code == 400
    assert client.post("/auth/verify-email", json={"token": second.token}).status_code == 200


def test_register_survives_mail_server_outage(client, db_session, no_real_email):
    no_real_email.side_effect = smtplib.SMTPException("mail server down")

    resp = _register(client, "outage@example.com")

    assert resp.status_code == 201
    db_session.commit()
    assert db_session.query(User).filter(User.email == "outage@example.com").count() == 1


# -- email verification ---------------------------------------------------------------


def test_login_blocked_until_email_verified(client):
    _register(client, "pending@example.com")

    resp = client.post("/auth/login", json={"email": "pending@example.com", "password": STRONG})

    assert resp.status_code == 403


def test_verify_email_then_login_sends_otp(client, db_session, latest_auth_token):
    _register(client, "verifyme@example.com")
    verify_token = latest_auth_token(db_session, AuthTokenPurpose.verify_email)

    assert client.post("/auth/verify-email", json={"token": verify_token.token}).status_code == 200

    login_resp = client.post("/auth/login", json={"email": "verifyme@example.com", "password": STRONG})
    assert login_resp.status_code == 200
    assert login_resp.json() == {"otp_required": True}
    otp = latest_auth_token(db_session, AuthTokenPurpose.login_otp)
    assert len(otp.token) == 6


def test_verify_email_rejects_unknown_token(client):
    assert client.post("/auth/verify-email", json={"token": "not-a-real-token"}).status_code == 400


def test_resend_verification_issues_new_token(client, db_session, latest_auth_token):
    _register(client, "resend@example.com")
    first = latest_auth_token(db_session, AuthTokenPurpose.verify_email)
    first_id = first.id

    assert client.post("/auth/resend-verification", json={"email": "resend@example.com"}).status_code == 200

    second = latest_auth_token(db_session, AuthTokenPurpose.verify_email)
    assert second.id != first_id and not second.used


def test_resend_verification_silent_for_unknown_email(client):
    assert client.post("/auth/resend-verification", json={"email": "ghost@example.com"}).status_code == 200


def test_resend_verification_noop_if_already_verified(client, make_user, db_session):
    make_user(email="already@example.com")

    resp = client.post("/auth/resend-verification", json={"email": "already@example.com"})

    assert resp.status_code == 200
    assert _count_tokens(db_session, AuthTokenPurpose.verify_email) == 0


# -- login + 2FA ----------------------------------------------------------------------


def test_login_wrong_password(client, make_user):
    make_user(email="alice@example.com")

    resp = client.post("/auth/login", json={"email": "alice@example.com", "password": "wrong-password"})

    assert resp.status_code == 401


def test_login_unknown_email_looks_the_same_as_wrong_password(client, make_user):
    make_user(email="real@example.com")

    wrong = client.post("/auth/login", json={"email": "real@example.com", "password": "nope-nope-nope"})
    ghost = client.post("/auth/login", json={"email": "ghost@example.com", "password": "nope-nope-nope"})

    assert wrong.status_code == ghost.status_code == 401
    assert wrong.json() == ghost.json()


def test_verify_password_without_a_hash_is_always_false():
    # Used for unknown emails (so they cost a bcrypt check too) — must never
    # succeed, not even for the throwaway string the dummy hash was made from.
    assert verify_password("not-a-real-password", None) is False


def test_overlong_password_is_just_a_failed_login_not_a_server_error(client, make_user):
    # bcrypt refuses input over 72 bytes; that must come back as a normal 401.
    make_user(email="longpw@example.com")

    resp = client.post("/auth/login", json={"email": "longpw@example.com", "password": "x" * 200})

    assert resp.status_code == 401


def test_hashes_made_by_the_old_passlib_setup_still_verify():
    # The seeded users' hashes came from passlib's bcrypt scheme; the app now
    # calls bcrypt directly. Both write standard "$2b$..." hashes — this pins
    # that the existing accounts keep working across the switch.
    import bcrypt

    legacy = bcrypt.hashpw(b"old-account-pw", bcrypt.gensalt(rounds=12, prefix=b"2b")).decode()

    assert legacy.startswith("$2b$12$")
    assert verify_password("old-account-pw", legacy) is True
    assert verify_password("another-password", legacy) is False


def test_login_is_case_insensitive_on_email(client, make_user):
    make_user(email="casey@example.com")

    resp = client.post("/auth/login", json={"email": "  CaSeY@Example.com", "password": "correct-password"})

    assert resp.status_code == 200


def test_lapsed_account_can_still_log_in(client, make_user):
    # active=False means "no access to content", not "locked out" — otherwise
    # a customer whose plan lapsed could never log in to renew it.
    make_user(email="lapsed@example.com", active=False)

    resp = client.post("/auth/login", json={"email": "lapsed@example.com", "password": "correct-password"})

    assert resp.status_code == 200
    assert resp.json() == {"otp_required": True}


def test_full_login_flow_issues_access_token(client, make_user, db_session, latest_auth_token):
    make_user(email="bob@example.com", product="starter")

    assert client.post(
        "/auth/login", json={"email": "bob@example.com", "password": "correct-password"}
    ).status_code == 200
    otp = latest_auth_token(db_session, AuthTokenPurpose.login_otp)
    otp_resp = client.post("/auth/verify-otp", json={"email": "bob@example.com", "code": otp.token})
    assert otp_resp.status_code == 200
    token = otp_resp.json()["access_token"]

    me_resp = client.get("/me", headers={"Authorization": f"Bearer {token}"})
    assert me_resp.status_code == 200
    assert me_resp.json()["email"] == "bob@example.com"
    assert me_resp.json()["product"] == "starter"


def test_login_failure_counter_resets_after_a_successful_login(client, make_user):
    make_user(email="forgetful@example.com")
    bad = {"email": "forgetful@example.com", "password": "wrong-password"}
    good = {"email": "forgetful@example.com", "password": "correct-password"}

    for _ in range(4):
        assert client.post("/auth/login", json=bad).status_code == 401
    assert client.post("/auth/login", json=good).status_code == 200
    # Without the reset this fifth wrong guess would tip over the limit.
    for _ in range(4):
        assert client.post("/auth/login", json=bad).status_code == 401


def test_login_rate_limited_after_too_many_failures(client, make_user):
    make_user(email="ratelimited@example.com")

    for _ in range(5):
        resp = client.post("/auth/login", json={"email": "ratelimited@example.com", "password": "wrong"})
        assert resp.status_code == 401

    resp = client.post("/auth/login", json={"email": "ratelimited@example.com", "password": "wrong"})
    assert resp.status_code == 429
    # And a locked-out address can't be unlocked by guessing the right password.
    right = client.post(
        "/auth/login", json={"email": "ratelimited@example.com", "password": "correct-password"}
    )
    assert right.status_code == 429


def test_login_code_emails_are_rate_limited(client, make_user):
    make_user(email="spammed@example.com")
    creds = {"email": "spammed@example.com", "password": "correct-password"}

    for _ in range(5):
        assert client.post("/auth/login", json=creds).status_code == 200

    assert client.post("/auth/login", json=creds).status_code == 429


def test_login_reports_503_if_the_code_cant_be_emailed(client, make_user, no_real_email):
    make_user(email="nomail@example.com")
    no_real_email.side_effect = smtplib.SMTPException("mail server down")

    resp = client.post("/auth/login", json={"email": "nomail@example.com", "password": "correct-password"})

    assert resp.status_code == 503


def test_verify_otp_rejects_wrong_code(client, make_user):
    make_user(email="carol@example.com")
    client.post("/auth/login", json={"email": "carol@example.com", "password": "correct-password"})

    resp = client.post("/auth/verify-otp", json={"email": "carol@example.com", "code": "000000"})

    assert resp.status_code == 401


def test_verify_otp_for_unknown_email_gives_the_same_error(client):
    resp = client.post("/auth/verify-otp", json={"email": "ghost@example.com", "code": "123456"})

    assert resp.status_code == 401
    assert resp.json()["detail"] == "Invalid or expired code"


def test_verify_otp_cannot_be_reused(client, make_user, db_session, latest_auth_token):
    make_user(email="dave@example.com")
    client.post("/auth/login", json={"email": "dave@example.com", "password": "correct-password"})
    otp = latest_auth_token(db_session, AuthTokenPurpose.login_otp)
    code = otp.token

    assert client.post("/auth/verify-otp", json={"email": "dave@example.com", "code": code}).status_code == 200
    assert client.post("/auth/verify-otp", json={"email": "dave@example.com", "code": code}).status_code == 401


def test_requesting_a_new_code_kills_the_old_one(client, make_user, db_session, latest_auth_token):
    make_user(email="newcode@example.com")
    creds = {"email": "newcode@example.com", "password": "correct-password"}
    client.post("/auth/login", json=creds)
    old_code = latest_auth_token(db_session, AuthTokenPurpose.login_otp).token
    client.post("/auth/login", json=creds)
    new_code = latest_auth_token(db_session, AuthTokenPurpose.login_otp).token

    assert old_code != new_code
    stale = client.post("/auth/verify-otp", json={"email": "newcode@example.com", "code": old_code})
    assert stale.status_code == 401
    fresh = client.post("/auth/verify-otp", json={"email": "newcode@example.com", "code": new_code})
    assert fresh.status_code == 200


def test_long_expired_tokens_are_purged_when_a_new_one_is_issued(client, make_user, db_session):
    from datetime import timedelta

    from app.models import utcnow_naive

    stale_owner = make_user(email="stale@example.com")
    db_session.add(
        AuthToken(
            user_id=stale_owner.id,
            purpose=AuthTokenPurpose.login_otp,
            token="123456",
            expires_at=utcnow_naive() - timedelta(days=3),
        )
    )
    make_user(email="fresh@example.com")
    db_session.commit()

    client.post("/auth/login", json={"email": "fresh@example.com", "password": "correct-password"})

    db_session.commit()
    tokens = db_session.query(AuthToken).all()
    assert tokens  # the fresh login's own code is there...
    assert all(t.user_id != stale_owner.id for t in tokens)  # ...the long-expired one isn't


def test_otp_guessing_is_rate_limited(client, make_user, db_session, latest_auth_token):
    make_user(email="guessed@example.com")
    client.post("/auth/login", json={"email": "guessed@example.com", "password": "correct-password"})
    real_code = latest_auth_token(db_session, AuthTokenPurpose.login_otp).token
    wrong = "000000" if real_code != "000000" else "111111"

    for _ in range(5):
        r = client.post("/auth/verify-otp", json={"email": "guessed@example.com", "code": wrong})
        assert r.status_code == 401

    # Locked: even the correct code is refused now.
    r = client.post("/auth/verify-otp", json={"email": "guessed@example.com", "code": real_code})
    assert r.status_code == 429


def test_me_requires_token(client):
    assert client.get("/me").status_code == 401


def test_me_rejects_garbage_token(client):
    resp = client.get("/me", headers={"Authorization": "Bearer not-a-real-token"})

    assert resp.status_code == 401
    # Marks it as a token problem (vs. e.g. a wrong password, which is also a
    # 401) so the frontend knows to send the user back to the login page.
    assert resp.headers["www-authenticate"] == "Bearer"


# -- password reset -------------------------------------------------------------------


def test_request_password_reset_is_silent_for_unknown_email(client):
    assert client.post("/auth/request-password-reset", json={"email": "ghost@example.com"}).status_code == 200


def test_password_reset_flow_changes_password_and_logs_everyone_out(
    client, logged_in_user, db_session, latest_auth_token, no_real_email
):
    _user, old_session = logged_in_user(email="erin@example.com")
    client.post("/auth/request-password-reset", json={"email": "erin@example.com"})
    reset_token = latest_auth_token(db_session, AuthTokenPurpose.reset_password)
    no_real_email.reset_mock()

    resp = client.post(
        "/auth/reset-password", json={"token": reset_token.token, "new_password": "new-password-123"}
    )

    assert resp.status_code == 200
    db_session.commit()
    refreshed = db_session.query(User).filter(User.email == "erin@example.com").one()
    assert verify_password("new-password-123", refreshed.password_hash)
    # The session that was open before the reset no longer works.
    assert client.get("/me", headers=old_session).status_code == 401
    # And the owner was told.
    assert "changed" in no_real_email.call_args.args[1].lower()


def test_password_reset_also_verifies_an_unverified_account(client, db_session, latest_auth_token):
    _register(client, "unverified@example.com")
    client.post("/auth/request-password-reset", json={"email": "unverified@example.com"})
    reset_token = latest_auth_token(db_session, AuthTokenPurpose.reset_password)

    client.post("/auth/reset-password", json={"token": reset_token.token, "new_password": "brand-new-pw1"})

    db_session.commit()
    user = db_session.query(User).filter(User.email == "unverified@example.com").one()
    assert user.email_verified is True


def test_reset_password_rejects_unknown_token(client):
    resp = client.post("/auth/reset-password", json={"token": "nope", "new_password": "whatever123"})

    assert resp.status_code == 400


def test_reset_password_rejects_weak_password(client, make_user, db_session, latest_auth_token):
    make_user(email="weakreset@example.com")
    client.post("/auth/request-password-reset", json={"email": "weakreset@example.com"})
    reset_token = latest_auth_token(db_session, AuthTokenPurpose.reset_password)

    resp = client.post("/auth/reset-password", json={"token": reset_token.token, "new_password": "short"})

    assert resp.status_code == 422


def test_reset_token_cannot_be_reused(client, make_user, db_session, latest_auth_token):
    make_user(email="frank@example.com")
    client.post("/auth/request-password-reset", json={"email": "frank@example.com"})
    token_value = latest_auth_token(db_session, AuthTokenPurpose.reset_password).token

    first = client.post("/auth/reset-password", json={"token": token_value, "new_password": "first-password"})
    assert first.status_code == 200
    second = client.post("/auth/reset-password", json={"token": token_value, "new_password": "second-password"})
    assert second.status_code == 400


def test_asking_for_another_reset_link_kills_the_previous_one(client, make_user, db_session, latest_auth_token):
    make_user(email="twice@example.com")
    client.post("/auth/request-password-reset", json={"email": "twice@example.com"})
    first = latest_auth_token(db_session, AuthTokenPurpose.reset_password).token
    client.post("/auth/request-password-reset", json={"email": "twice@example.com"})
    second = latest_auth_token(db_session, AuthTokenPurpose.reset_password).token

    stale = client.post("/auth/reset-password", json={"token": first, "new_password": "attacker-pw-1"})
    assert stale.status_code == 400
    fresh = client.post("/auth/reset-password", json={"token": second, "new_password": "legit-password-1"})
    assert fresh.status_code == 200


# -- change password ------------------------------------------------------------------


def test_change_password_success_logs_out_other_sessions_but_not_this_one(client, logged_in_user, db_session):
    user, old_session = logged_in_user(email="changeme@example.com")

    resp = client.post(
        "/auth/change-password",
        json={"current_password": "correct-password", "new_password": "brand-new-password"},
        headers=old_session,
    )

    assert resp.status_code == 200
    new_session = {"Authorization": f"Bearer {resp.json()['access_token']}"}
    db_session.commit()
    db_session.refresh(user)
    assert verify_password("brand-new-password", user.password_hash)
    assert client.get("/me", headers=old_session).status_code == 401
    assert client.get("/me", headers=new_session).status_code == 200


def test_change_password_wrong_current_password(client, logged_in_user):
    _user, headers = logged_in_user(email="wrongcur@example.com")

    resp = client.post(
        "/auth/change-password",
        json={"current_password": "not-the-password", "new_password": "brand-new-password"},
        headers=headers,
    )

    assert resp.status_code == 401


def test_change_password_rejects_weak_new_password(client, logged_in_user):
    _user, headers = logged_in_user(email="weaknew@example.com")

    resp = client.post(
        "/auth/change-password",
        json={"current_password": "correct-password", "new_password": "short"},
        headers=headers,
    )

    assert resp.status_code == 422


def test_change_password_requires_auth(client):
    resp = client.post("/auth/change-password", json={"current_password": "x", "new_password": "y12345678"})

    assert resp.status_code == 401
