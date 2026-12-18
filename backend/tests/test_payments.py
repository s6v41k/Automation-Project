import hashlib
import hmac
import json
import time
from types import SimpleNamespace

import pytest
import stripe

from app.models import Invoice, InvoiceStatus

SECRET = "whsec_test_secret"


@pytest.fixture()
def card_on(monkeypatch):
    monkeypatch.setattr("app.routers.payments.STRIPE_SECRET_KEY", "sk_test_123")
    monkeypatch.setattr("app.routers.payments.STRIPE_WEBHOOK_SECRET", SECRET)


def _order(client, headers, product="monthly"):
    resp = client.post("/orders", json={"product": product, "accept_terms": True}, headers=headers)
    assert resp.status_code == 201
    return resp.json()


def _invoice(db_session, order):
    db_session.commit()
    return db_session.query(Invoice).filter(Invoice.invoice_number == order["invoice_number"]).one()


def _event(invoice, *, kind="checkout.session.completed", paid="paid", cents=None, currency="eur", session_id="cs_test_1"):
    total = round((float(invoice.amount) + float(invoice.vat_amount)) * 100) if cents is None else cents
    return {
        "id": "evt_1",
        "type": kind,
        "data": {
            "object": {
                "id": session_id,
                "client_reference_id": str(invoice.id),
                "payment_status": paid,
                "amount_total": total,
                "currency": currency,
            }
        },
    }


def _post_event(client, event, secret=SECRET, signature=None):
    body = json.dumps(event).encode()
    stamp = int(time.time())
    digest = hmac.new(secret.encode(), f"{stamp}.".encode() + body, hashlib.sha256).hexdigest()
    return client.post(
        "/webhooks/stripe",
        content=body,
        headers={"stripe-signature": signature or f"t={stamp},v1={digest}", "content-type": "application/json"},
    )


# --- switched on / off ------------------------------------------------------


def test_card_payments_are_off_without_keys(client, logged_in_user):
    assert client.get("/payment-info").json()["card_enabled"] is False
    _, headers = logged_in_user()
    order = _order(client, headers)
    assert client.post(f"/orders/{order['id']}/checkout", headers=headers).status_code == 503
    assert client.post("/webhooks/stripe", content=b"{}").status_code == 404


def test_payment_info_says_when_cards_are_on(client, card_on):
    assert client.get("/payment-info").json()["card_enabled"] is True


# --- starting a checkout ----------------------------------------------------


def test_checkout_sends_the_customer_to_stripe_for_the_invoice_total(
    client, db_session, logged_in_user, card_on, monkeypatch
):
    seen = {}

    def fake_create(invoice, order):
        seen.update(cents=round((float(invoice.amount) + float(invoice.vat_amount)) * 100), email=order.email)
        return SimpleNamespace(id="cs_test_abc", url="https://checkout.stripe.example/pay/cs_test_abc")

    monkeypatch.setattr("app.routers.payments._create_session", fake_create)
    user, headers = logged_in_user()
    order = _order(client, headers)

    resp = client.post(f"/orders/{order['id']}/checkout", headers=headers)
    assert resp.status_code == 200
    assert resp.json() == {"url": "https://checkout.stripe.example/pay/cs_test_abc"}
    assert seen == {"cents": 1815, "email": user.email}  # 15.00 + 21 % VAT
    assert _invoice(db_session, order).stripe_session_id == "cs_test_abc"


def test_checkout_needs_login_and_your_own_unpaid_order(client, db_session, logged_in_user, card_on, monkeypatch):
    monkeypatch.setattr(
        "app.routers.payments._create_session", lambda i, o: SimpleNamespace(id="cs", url="https://x.example")
    )
    _, mine = logged_in_user()
    _, theirs = logged_in_user()
    order = _order(client, mine)

    assert client.post(f"/orders/{order['id']}/checkout").status_code in (401, 403)
    assert client.post(f"/orders/{order['id']}/checkout", headers=theirs).status_code == 404
    assert client.post("/orders/9999/checkout", headers=mine).status_code == 404

    _invoice(db_session, order).status = InvoiceStatus.paid
    db_session.commit()
    assert client.post(f"/orders/{order['id']}/checkout", headers=mine).status_code == 409


def test_checkout_survives_stripe_being_down(client, logged_in_user, card_on, monkeypatch):
    def boom(invoice, order):
        raise stripe.APIConnectionError("no route to Stripe")

    monkeypatch.setattr("app.routers.payments._create_session", boom)
    _, headers = logged_in_user()
    order = _order(client, headers)
    resp = client.post(f"/orders/{order['id']}/checkout", headers=headers)
    assert resp.status_code == 502
    assert "bank transfer" in resp.json()["detail"]


# --- the webhook ------------------------------------------------------------


def test_a_paid_session_marks_the_invoice_paid_and_starts_the_plan(client, db_session, logged_in_user, card_on):
    user, headers = logged_in_user(active=False)
    order = _order(client, headers)
    invoice = _invoice(db_session, order)

    resp = _post_event(client, _event(invoice))
    assert resp.status_code == 200

    db_session.refresh(invoice)
    db_session.refresh(user)
    assert invoice.status == InvoiceStatus.paid
    assert invoice.stripe_session_id == "cs_test_1"
    assert user.active is True
    assert user.end_date is not None


def test_the_same_event_twice_extends_the_plan_only_once(client, db_session, logged_in_user, card_on):
    user, headers = logged_in_user(active=False)
    order = _order(client, headers)
    invoice = _invoice(db_session, order)

    _post_event(client, _event(invoice))
    db_session.refresh(user)
    first_end = user.end_date
    assert _post_event(client, _event(invoice)).status_code == 200
    db_session.refresh(user)
    assert user.end_date == first_end


def test_a_forged_or_unsigned_event_is_refused(client, db_session, logged_in_user, card_on):
    _, headers = logged_in_user(active=False)
    invoice = _invoice(db_session, _order(client, headers))

    assert _post_event(client, _event(invoice), secret="whsec_someone_else").status_code == 400
    assert _post_event(client, _event(invoice), signature="garbage").status_code == 400
    assert client.post("/webhooks/stripe", content=json.dumps(_event(invoice))).status_code == 400
    db_session.refresh(invoice)
    assert invoice.status == InvoiceStatus.unpaid


def test_an_unfinished_payment_does_not_activate_anything(client, db_session, logged_in_user, card_on):
    _, headers = logged_in_user(active=False)
    invoice = _invoice(db_session, _order(client, headers))
    assert _post_event(client, _event(invoice, paid="unpaid")).status_code == 200
    db_session.refresh(invoice)
    assert invoice.status == InvoiceStatus.unpaid


def test_the_delayed_confirmation_event_also_counts(client, db_session, logged_in_user, card_on):
    _, headers = logged_in_user(active=False)
    invoice = _invoice(db_session, _order(client, headers))
    assert _post_event(client, _event(invoice, kind="checkout.session.async_payment_succeeded")).status_code == 200
    db_session.refresh(invoice)
    assert invoice.status == InvoiceStatus.paid


def test_a_wrong_amount_goes_to_review_instead_of_paying(client, db_session, logged_in_user, card_on):
    user, headers = logged_in_user(active=False)
    invoice = _invoice(db_session, _order(client, headers))
    assert _post_event(client, _event(invoice, cents=100)).status_code == 200
    db_session.refresh(invoice)
    db_session.refresh(user)
    assert invoice.status == InvoiceStatus.mismatched
    assert user.active is False


def test_money_for_a_cancelled_order_is_not_activated(client, db_session, logged_in_user, card_on):
    user, headers = logged_in_user(active=False)
    order = _order(client, headers)
    client.post(f"/orders/{order['id']}/cancel", headers=headers)
    invoice = _invoice(db_session, order)
    assert _post_event(client, _event(invoice)).status_code == 200
    db_session.refresh(invoice)
    db_session.refresh(user)
    assert invoice.status == InvoiceStatus.cancelled
    assert user.active is False


def test_events_we_dont_handle_or_that_name_no_invoice_are_acknowledged(client, db_session, logged_in_user, card_on):
    _, headers = logged_in_user()
    invoice = _invoice(db_session, _order(client, headers))
    assert _post_event(client, {"id": "evt_2", "type": "customer.created", "data": {"object": {}}}).status_code == 200
    stray = _event(invoice)
    stray["data"]["object"]["client_reference_id"] = "999999"
    assert _post_event(client, stray).status_code == 200
    stray["data"]["object"]["client_reference_id"] = None
    assert _post_event(client, stray).status_code == 200
