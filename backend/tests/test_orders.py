import smtplib
from datetime import date, timedelta

from app.models import BankTransaction, Invoice, InvoiceStatus, Order, User


def _buy(client, headers, product="monthly", accept_terms=True):
    return client.post("/orders", json={"product": product, "accept_terms": accept_terms}, headers=headers)


def test_list_products_shows_net_vat_and_total(client):
    resp = client.get("/products")

    assert resp.status_code == 200
    by_name = {p["product"]: p for p in resp.json()}
    assert {n: p["price"] for n, p in by_name.items()} == {
        "single": 39.00,
        "monthly": 15.00,
        "yearly": 149.00,
        "team": 599.00,
    }
    monthly = by_name["monthly"]
    assert monthly["vat_amount"] == 3.15
    assert monthly["total"] == 18.15
    assert monthly["duration_days"] == 30
    assert by_name["single"]["duration_days"] is None  # one-off, no expiry


def test_payment_info_is_empty_until_configured(client, monkeypatch):
    monkeypatch.setattr("app.routers.orders.PAYMENT_IBAN", "")
    monkeypatch.setattr("app.routers.orders.PAYMENT_BENEFICIARY", "")
    assert client.get("/payment-info").json() == {"beneficiary": None, "iban": None, "card_enabled": False}

    monkeypatch.setattr("app.routers.orders.PAYMENT_IBAN", "BE68 5390 0754 7034")
    monkeypatch.setattr("app.routers.orders.PAYMENT_BENEFICIARY", "LoopCasts BV")
    assert client.get("/payment-info").json() == {
        "beneficiary": "LoopCasts BV",
        "iban": "BE68 5390 0754 7034",
        "card_enabled": False,
    }


def test_my_orders_requires_auth(client):
    assert client.get("/orders/me").status_code == 401


def test_my_orders_empty_for_new_user(client, logged_in_user):
    _user, headers = logged_in_user(email="noorders@example.com")

    resp = client.get("/orders/me", headers=headers)

    assert resp.status_code == 200
    assert resp.json() == []


def test_create_order_creates_order_and_unpaid_invoice(client, logged_in_user, db_session):
    user, headers = logged_in_user(email="buyer@example.com")

    resp = _buy(client, headers, "monthly")

    assert resp.status_code == 201
    body = resp.json()
    assert body["product"] == "monthly"
    assert body["price"] == 15.00
    assert body["vat_amount"] == 3.15
    assert body["total"] == 18.15
    assert body["invoice_status"] == "unpaid"
    assert body["invoice_number"].startswith(f"{date.today().year}-")

    db_session.commit()
    order = db_session.query(Order).filter(Order.id == body["id"]).one()
    assert order.user_id == user.id
    assert order.consent_at is not None
    assert len(order.invoices) == 1
    assert float(order.invoices[0].amount) == 15.00


def test_create_order_requires_accepting_the_terms(client, logged_in_user, db_session):
    _user, headers = logged_in_user(email="noconsent@example.com")

    assert _buy(client, headers, accept_terms=False).status_code == 422
    missing = client.post("/orders", json={"product": "monthly"}, headers=headers)
    assert missing.status_code == 422
    db_session.commit()
    assert db_session.query(Order).count() == 0


def test_create_order_sends_confirmation_email_with_payment_reference(client, logged_in_user, no_real_email):
    _user, headers = logged_in_user(email="confirmme@example.com")
    no_real_email.reset_mock()  # logging in already sent one OTP email

    resp = _buy(client, headers, "single")

    assert resp.status_code == 201
    no_real_email.assert_called_once()
    to, subject, body = no_real_email.call_args.args
    assert to == "confirmme@example.com"
    assert "order" in subject.lower()
    assert resp.json()["invoice_number"] in body  # the bank-transfer reference
    assert "47.19" in body  # 39 + 8.19 VAT — total shown up front
    assert "does not renew automatically" in body


def test_create_order_survives_mail_server_outage(client, logged_in_user, no_real_email):
    _user, headers = logged_in_user(email="outage@example.com")
    no_real_email.side_effect = smtplib.SMTPException("mail server down")

    assert _buy(client, headers).status_code == 201


def test_create_order_rejects_unknown_product(client, logged_in_user):
    _user, headers = logged_in_user(email="badproduct@example.com")

    assert _buy(client, headers, "lifetime-ultra").status_code == 400


def test_my_orders_lists_created_order(client, logged_in_user):
    _user, headers = logged_in_user(email="lister@example.com")
    _buy(client, headers, "yearly")

    resp = client.get("/orders/me", headers=headers)

    assert resp.status_code == 200
    assert len(resp.json()) == 1
    assert resp.json()[0]["product"] == "yearly"


def test_paying_order_invoice_activates_and_extends_user(client, logged_in_user, internal_headers, db_session):
    user, headers = logged_in_user(email="getpaid@example.com")
    order_id = _buy(client, headers, "monthly").json()["id"]

    db_session.commit()
    invoice = db_session.query(Order).filter(Order.id == order_id).one().invoices[0]
    txn = BankTransaction(date=invoice.invoice_date, counterparty_name="Test Payer", amount=invoice.amount)
    db_session.add(txn)
    db_session.commit()
    db_session.refresh(txn)

    resp = client.post(
        f"/internal/payments/{txn.id}/match", json={"invoice_id": invoice.id}, headers=internal_headers
    )
    assert resp.status_code == 200

    db_session.commit()
    refreshed = db_session.query(User).filter(User.id == user.id).one()
    assert refreshed.active is True
    assert refreshed.end_date == date.today() + timedelta(days=30)


def test_lapsed_user_can_renew_by_paying(client, logged_in_user, internal_headers, db_session):
    # The whole point of letting a lapsed account log in: buy, pay, be active again.
    user, headers = logged_in_user(email="comeback@example.com", active=False, end_date=date(2020, 1, 1))
    order_id = _buy(client, headers, "yearly").json()["id"]
    db_session.commit()
    invoice = db_session.query(Order).filter(Order.id == order_id).one().invoices[0]
    txn = BankTransaction(date=invoice.invoice_date, counterparty_name="Comeback", amount=invoice.amount)
    db_session.add(txn)
    db_session.commit()
    db_session.refresh(txn)

    client.post(f"/internal/payments/{txn.id}/match", json={"invoice_id": invoice.id}, headers=internal_headers)

    db_session.commit()
    refreshed = db_session.query(User).filter(User.id == user.id).one()
    assert refreshed.active is True
    assert refreshed.end_date == date.today() + timedelta(days=365)  # from today, not the old 2020 date


# -- cancelling ----------------------------------------------------------------------


def test_cancel_unpaid_order(client, logged_in_user, db_session):
    _user, headers = logged_in_user(email="oops@example.com")
    order_id = _buy(client, headers).json()["id"]

    resp = client.post(f"/orders/{order_id}/cancel", headers=headers)

    assert resp.status_code == 200
    assert resp.json()["invoice_status"] == "cancelled"
    db_session.commit()
    assert db_session.query(Invoice).one().status == InvoiceStatus.cancelled


def test_cancel_twice_is_a_conflict(client, logged_in_user):
    _user, headers = logged_in_user(email="twice@example.com")
    order_id = _buy(client, headers).json()["id"]
    client.post(f"/orders/{order_id}/cancel", headers=headers)

    assert client.post(f"/orders/{order_id}/cancel", headers=headers).status_code == 409


def test_cannot_cancel_a_paid_order(client, logged_in_user, db_session):
    _user, headers = logged_in_user(email="paid@example.com")
    order_id = _buy(client, headers).json()["id"]
    db_session.commit()
    db_session.query(Invoice).update({"status": InvoiceStatus.paid})
    db_session.commit()

    assert client.post(f"/orders/{order_id}/cancel", headers=headers).status_code == 409


def test_cannot_cancel_someone_elses_order(client, logged_in_user):
    _owner, owner_headers = logged_in_user(email="owner@example.com")
    order_id = _buy(client, owner_headers).json()["id"]
    _other, other_headers = logged_in_user(email="intruder@example.com")

    assert client.post(f"/orders/{order_id}/cancel", headers=other_headers).status_code == 404


def test_cancelled_invoice_is_not_a_matching_candidate(client, logged_in_user, internal_headers, db_session):
    _user, headers = logged_in_user(email="cancelled@example.com")
    order_id = _buy(client, headers, "monthly").json()["id"]
    client.post(f"/orders/{order_id}/cancel", headers=headers)
    db_session.commit()
    txn = BankTransaction(date=date.today(), counterparty_name="Late Payer", amount=15.00)
    db_session.add(txn)
    db_session.commit()
    db_session.refresh(txn)

    resp = client.get(f"/internal/payments/{txn.id}/candidates", headers=internal_headers)

    assert resp.status_code == 200
    assert resp.json() == []


def test_matching_a_payment_to_a_cancelled_invoice_is_refused(client, logged_in_user, internal_headers, db_session):
    _user, headers = logged_in_user(email="cancelled2@example.com")
    order_id = _buy(client, headers).json()["id"]
    client.post(f"/orders/{order_id}/cancel", headers=headers)
    db_session.commit()
    invoice = db_session.query(Invoice).one()
    txn = BankTransaction(date=date.today(), counterparty_name="Late Payer", amount=invoice.amount)
    db_session.add(txn)
    db_session.commit()
    db_session.refresh(txn)

    resp = client.post(
        f"/internal/payments/{txn.id}/match", json={"invoice_id": invoice.id}, headers=internal_headers
    )

    assert resp.status_code == 409
