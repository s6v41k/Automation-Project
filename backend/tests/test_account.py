from datetime import date, timedelta

from app.models import AuthToken, BankTransaction, Invoice, InvoiceStatus, Order, User
from app.security import create_unsubscribe_token, decode_unsubscribe_token


def _historical_order(db_session, email, *, user_id=None, invoice_number="2026-0001"):
    """An order like the ones imported from the original Excel export: same
    person (by email), but no user_id, and with the fuller customer details."""
    order = Order(
        customer_name="Hist Orical",
        email=email,
        company="Hist BV",
        vat_number="BE0123456789",
        country="BE",
        product="yearly",
        price=149,
        order_date=date(2026, 1, 5),
        user_id=user_id,
    )
    db_session.add(order)
    db_session.flush()
    invoice = Invoice(
        invoice_number=invoice_number,
        order_id=order.id,
        invoice_date=date(2026, 1, 5),
        amount=149,
        vat_amount=31.29,
        status=InvoiceStatus.paid,
    )
    db_session.add(invoice)
    db_session.flush()
    db_session.add(
        BankTransaction(
            date=date(2026, 1, 7),
            counterparty_name="Hist Orical",
            amount=180.29,
            remark=invoice_number,
            matched_invoice_id=invoice.id,
        )
    )
    db_session.commit()
    return order


# -- data export ---------------------------------------------------------------------


def test_export_requires_auth(client):
    assert client.get("/me/export").status_code == 401


def test_export_contains_my_data_and_nobody_elses(client, logged_in_user, db_session):
    user, headers = logged_in_user(email="exporter@example.com")
    _historical_order(db_session, "exporter@example.com", invoice_number="2026-0001")
    _historical_order(db_session, "someone.else@example.com", invoice_number="2026-0002")
    client.post("/orders", json={"product": "monthly", "accept_terms": True}, headers=headers)

    resp = client.get("/me/export", headers=headers)

    assert resp.status_code == 200
    assert "attachment" in resp.headers["content-disposition"]
    data = resp.json()
    assert data["account"]["email"] == "exporter@example.com"
    # Historical order (matched by email) plus the one just bought.
    plans = sorted(o["plan"] for o in data["orders"])
    assert plans == ["monthly", "yearly"]
    historical = next(o for o in data["orders"] if o["plan"] == "yearly")
    assert historical["company"] == "Hist BV"
    assert historical["vat_number"] == "BE0123456789"
    assert historical["invoices"][0]["payments"][0]["amount"] == 180.29
    # Nobody else's data, and no secrets.
    text = resp.text
    assert "someone.else@example.com" not in text
    assert "2026-0002" not in text
    assert user.password_hash not in text
    assert "password" not in {k.lower() for k in data["account"]}


# -- account deletion ----------------------------------------------------------------


def test_delete_account_requires_the_password(client, logged_in_user, db_session):
    user, headers = logged_in_user(email="staying@example.com")

    resp = client.post("/me/delete", json={"password": "not-my-password"}, headers=headers)

    assert resp.status_code == 401
    db_session.commit()
    assert db_session.query(User).filter(User.id == user.id).count() == 1


def test_delete_account_erases_user_keeps_invoices(client, logged_in_user, db_session, no_real_email):
    _user, headers = logged_in_user(email="leaving@example.com")
    order_id = client.post(
        "/orders", json={"product": "monthly", "accept_terms": True}, headers=headers
    ).json()["id"]
    no_real_email.reset_mock()

    resp = client.post("/me/delete", json={"password": "correct-password"}, headers=headers)

    assert resp.status_code == 200
    db_session.commit()
    assert db_session.query(User).filter(User.email == "leaving@example.com").count() == 0
    assert db_session.query(AuthToken).count() == 0
    # Accounting records survive, detached from the (now gone) account.
    order = db_session.query(Order).filter(Order.id == order_id).one()
    assert order.user_id is None
    assert len(order.invoices) == 1
    # The address is told it happened.
    assert no_real_email.call_args.args[0] == "leaving@example.com"
    assert "deleted" in no_real_email.call_args.args[1].lower()
    # The session that asked for it is dead.
    assert client.get("/me", headers=headers).status_code == 401


def test_the_same_email_can_sign_up_again_after_deleting(client, logged_in_user, db_session):
    _user, headers = logged_in_user(email="boomerang@example.com")
    client.post("/me/delete", json={"password": "correct-password"}, headers=headers)

    resp = client.post(
        "/auth/register",
        json={"email": "boomerang@example.com", "password": "fresh-start-pw1", "accept_terms": True},
    )

    assert resp.status_code == 201
    db_session.commit()
    assert db_session.query(User).filter(User.email == "boomerang@example.com").count() == 1


def test_delete_account_password_guessing_is_rate_limited(client, logged_in_user):
    _user, headers = logged_in_user(email="guarded@example.com")

    for _ in range(5):
        assert client.post("/me/delete", json={"password": "nope"}, headers=headers).status_code == 401

    resp = client.post("/me/delete", json={"password": "correct-password"}, headers=headers)
    assert resp.status_code == 429


# -- email preferences / unsubscribe -------------------------------------------------


def test_me_exposes_reminder_preference_and_it_can_be_changed(client, logged_in_user):
    _user, headers = logged_in_user(email="prefs@example.com")
    assert client.get("/me", headers=headers).json()["email_reminders"] is True

    resp = client.patch("/me/preferences", json={"email_reminders": False}, headers=headers)

    assert resp.status_code == 200
    assert resp.json()["email_reminders"] is False
    assert client.get("/me", headers=headers).json()["email_reminders"] is False


def test_unsubscribe_link_turns_reminders_off_without_logging_in(client, make_user, db_session):
    user = make_user(email="unsub@example.com")
    token = create_unsubscribe_token(user.id)

    resp = client.post("/unsubscribe", json={"token": token})

    assert resp.status_code == 200
    db_session.commit()
    db_session.refresh(user)
    assert user.email_reminders is False


def test_unsubscribe_rejects_garbage_token(client):
    assert client.post("/unsubscribe", json={"token": "garbage"}).status_code == 401


def test_unsubscribe_token_is_not_a_login_token(client, make_user):
    # Same signing key, so this is exactly the confusion the "typ" claim stops.
    user = make_user(email="confused@example.com")
    token = create_unsubscribe_token(user.id)

    assert client.get("/me", headers={"Authorization": f"Bearer {token}"}).status_code == 401


def test_access_token_is_not_an_unsubscribe_token(client, logged_in_user):
    _user, headers = logged_in_user(email="reverse@example.com")
    access_token = headers["Authorization"].removeprefix("Bearer ")

    assert client.post("/unsubscribe", json={"token": access_token}).status_code == 401


def test_expiring_list_skips_opted_out_accounts(client, make_user, internal_headers):
    soon = date.today() + timedelta(days=3)
    make_user(email="reminded@example.com", end_date=soon)
    make_user(email="optedout@example.com", end_date=soon, email_reminders=False)

    resp = client.get("/internal/accounts/expiring?within_days=7", headers=internal_headers)

    assert {a["email"] for a in resp.json()} == {"reminded@example.com"}


def test_expiring_list_only_includes_unsubscribe_link_when_asked(client, make_user, internal_headers):
    user = make_user(email="linked@example.com", end_date=date.today() + timedelta(days=3))

    plain = client.get("/internal/accounts/expiring?within_days=7", headers=internal_headers).json()
    with_link = client.get(
        "/internal/accounts/expiring?within_days=7&include_unsubscribe_url=true", headers=internal_headers
    ).json()

    assert "unsubscribe_url" not in plain[0]
    url = with_link[0]["unsubscribe_url"]
    assert "/unsubscribe?token=" in url
    assert decode_unsubscribe_token(url.split("token=")[1]) == user.id
