import hashlib
import hmac
import json
import time
from datetime import date, timedelta
from types import SimpleNamespace

import pytest
import stripe

from app.models import AuditEntry, BankTransaction, Invoice, InvoiceStatus, User

SECRET = "whsec_test_secret"


@pytest.fixture()
def card_on(monkeypatch):
    monkeypatch.setattr("app.routers.payments.STRIPE_SECRET_KEY", "sk_test_123")
    monkeypatch.setattr("app.routers.payments.STRIPE_WEBHOOK_SECRET", SECRET)
    monkeypatch.setattr("app.routers.refunds_admin.STRIPE_SECRET_KEY", "sk_test_123")


def _signed(client, event):
    body = json.dumps(event).encode()
    stamp = int(time.time())
    digest = hmac.new(SECRET.encode(), f"{stamp}.".encode() + body, hashlib.sha256).hexdigest()
    return client.post(
        "/webhooks/stripe",
        content=body,
        headers={"stripe-signature": f"t={stamp},v1={digest}", "content-type": "application/json"},
    )


def _place(client, headers, db_session, product="monthly"):
    order = client.post("/orders", json={"product": product, "accept_terms": True}, headers=headers).json()
    db_session.commit()
    return db_session.query(Invoice).filter(Invoice.invoice_number == order["invoice_number"]).one()


def _pay_by_bank(client, db_session, invoice, internal_headers):
    txn = BankTransaction(date=date.today(), counterparty_name="Customer", amount=float(invoice.amount) + float(invoice.vat_amount))
    db_session.add(txn)
    db_session.commit()
    client.post(f"/internal/payments/{txn.id}/match", json={"invoice_id": invoice.id}, headers=internal_headers)
    db_session.refresh(invoice)


def _pay_by_card(client, db_session, invoice, intent="pi_test_1"):
    cents = round((float(invoice.amount) + float(invoice.vat_amount)) * 100)
    event = {
        "id": "evt_paid",
        "type": "checkout.session.completed",
        "data": {"object": {"id": "cs_1", "client_reference_id": str(invoice.id), "payment_status": "paid",
                            "amount_total": cents, "currency": "eur", "payment_intent": intent}},
    }
    assert _signed(client, event).status_code == 200
    db_session.expire_all()


@pytest.fixture()
def fake_stripe_refund(monkeypatch):
    calls = []

    class FakeRefunds:
        def create(self, params):
            calls.append(params)
            return SimpleNamespace(id="re_test_1")

    class FakeClient:
        def __init__(self, key):
            self.v1 = SimpleNamespace(refunds=FakeRefunds())

    monkeypatch.setattr(stripe, "StripeClient", FakeClient)
    return calls


def _refund(client, invoice, headers):
    return client.post(f"/internal/invoices/{invoice.id}/refund", headers=headers)


def test_refunding_a_bank_payment_takes_the_plan_back_and_says_staff_must_send_the_money(
    client, db_session, logged_in_user, internal_headers, no_real_email
):
    user, headers = logged_in_user(active=False, end_date=None)
    invoice = _place(client, headers, db_session)
    _pay_by_bank(client, db_session, invoice, internal_headers)
    db_session.refresh(user)
    assert user.active and user.end_date == date.today() + timedelta(days=30)
    no_real_email.reset_mock()

    body = _refund(client, invoice, internal_headers).json()
    assert body["method"] == "bank" and "yourself" in body["note"]
    db_session.expire_all()
    user = db_session.get(User, user.id)
    assert user.active is False and user.end_date == date.today()  # 30 days given, 30 taken
    assert db_session.get(Invoice, invoice.id).refund_ref == "manual"
    to, subject, text = no_real_email.call_args.args[:3]
    assert to == user.email and invoice.invoice_number in subject and "bank transfer" in text
    entry = db_session.query(AuditEntry).filter(AuditEntry.action == "invoice.refund").one()
    assert entry.actor == "automation" and invoice.invoice_number in entry.detail


def test_a_card_payment_is_refunded_through_stripe(client, db_session, logged_in_user, internal_headers, card_on, fake_stripe_refund):
    user, headers = logged_in_user(active=False, end_date=None)
    invoice = _place(client, headers, db_session, "yearly")
    _pay_by_card(client, db_session, invoice, "pi_abc")
    body = _refund(client, invoice, internal_headers).json()
    assert body["method"] == "card"
    cents = round(float(invoice.amount + invoice.vat_amount) * 100)
    assert fake_stripe_refund == [{"payment_intent": "pi_abc", "amount": cents, "reason": "requested_by_customer"}]
    db_session.expire_all()
    assert db_session.get(Invoice, invoice.id).refund_ref == "re_test_1"
    assert db_session.get(User, user.id).active is False


def test_a_longer_plan_bought_before_keeps_its_own_time(client, db_session, logged_in_user, internal_headers):
    user, headers = logged_in_user(end_date=date.today() + timedelta(days=100))
    invoice = _place(client, headers, db_session)
    _pay_by_bank(client, db_session, invoice, internal_headers)  # now 130 days ahead
    _refund(client, invoice, internal_headers)
    db_session.expire_all()
    user = db_session.get(User, user.id)
    assert user.active is True and user.end_date == date.today() + timedelta(days=100)


def test_the_customer_sees_the_order_as_refunded(client, db_session, logged_in_user, internal_headers):
    _, headers = logged_in_user(active=False, end_date=None)
    invoice = _place(client, headers, db_session)
    _pay_by_bank(client, db_session, invoice, internal_headers)
    _refund(client, invoice, internal_headers)
    assert [o["invoice_status"] for o in client.get("/orders/me", headers=headers).json()] == ["refunded"]


def test_it_cannot_be_refunded_twice_or_when_unpaid(client, db_session, logged_in_user, internal_headers):
    _, headers = logged_in_user()
    unpaid = _place(client, headers, db_session)
    assert _refund(client, unpaid, internal_headers).status_code == 409
    _pay_by_bank(client, db_session, unpaid, internal_headers)
    assert _refund(client, unpaid, internal_headers).status_code == 200
    assert _refund(client, unpaid, internal_headers).status_code == 409
    assert client.post("/internal/invoices/9999/refund", headers=internal_headers).status_code == 404


def test_stripe_refusing_changes_nothing(client, db_session, logged_in_user, internal_headers, card_on, monkeypatch):
    class Boom:
        def __init__(self, key):
            def create(params):
                raise stripe.StripeError("nope")

            self.v1 = SimpleNamespace(refunds=SimpleNamespace(create=create))

    monkeypatch.setattr(stripe, "StripeClient", Boom)
    user, headers = logged_in_user(active=False, end_date=None)
    invoice = _place(client, headers, db_session)
    _pay_by_card(client, db_session, invoice)
    assert _refund(client, invoice, internal_headers).status_code == 502
    db_session.expire_all()
    assert db_session.get(Invoice, invoice.id).refunded_at is None
    assert db_session.get(User, user.id).active is True


def test_a_card_invoice_cannot_be_refunded_here_when_stripe_is_off(client, db_session, logged_in_user, internal_headers, monkeypatch):
    _user, headers = logged_in_user(active=False, end_date=None)
    invoice = _place(client, headers, db_session)
    invoice.status = InvoiceStatus.paid
    invoice.stripe_payment_intent = "pi_x"
    db_session.commit()
    assert _refund(client, invoice, internal_headers).status_code == 503


def test_a_refund_made_on_stripes_dashboard_takes_the_plan_back(client, db_session, logged_in_user, card_on, no_real_email):
    user, headers = logged_in_user(active=False, end_date=None)
    invoice = _place(client, headers, db_session)
    _pay_by_card(client, db_session, invoice, "pi_dash")
    event = {"id": "evt_r", "type": "charge.refunded", "data": {"object": {"payment_intent": "pi_dash", "refunded": True}}}
    assert _signed(client, event).status_code == 200
    assert _signed(client, event).status_code == 200  # delivered twice: still one refund
    db_session.expire_all()
    assert db_session.get(Invoice, invoice.id).refund_ref == "stripe-dashboard"
    assert db_session.get(User, user.id).active is False
    assert db_session.query(AuditEntry).filter(AuditEntry.action == "invoice.refund").count() == 1
    assert no_real_email.call_args.args[0] == user.email


def test_a_partial_refund_on_stripe_changes_nothing(client, db_session, logged_in_user, card_on):
    user, headers = logged_in_user(active=False, end_date=None)
    invoice = _place(client, headers, db_session)
    _pay_by_card(client, db_session, invoice, "pi_part")
    event = {"id": "evt_p", "type": "charge.refunded", "data": {"object": {"payment_intent": "pi_part", "refunded": False}}}
    assert _signed(client, event).status_code == 200
    db_session.expire_all()
    assert db_session.get(Invoice, invoice.id).refunded_at is None and db_session.get(User, user.id).active is True


def test_staff_can_list_a_customers_invoices(client, db_session, logged_in_user, internal_headers):
    user, headers = logged_in_user(active=False, end_date=None)
    paid = _place(client, headers, db_session)
    _place(client, headers, db_session, "yearly")
    _pay_by_bank(client, db_session, paid, internal_headers)
    rows = client.get(f"/internal/users/{user.id}/invoices", headers=internal_headers).json()
    by_number = {r["invoice_number"]: r for r in rows}
    assert by_number[paid.invoice_number]["can_refund"] is True and by_number[paid.invoice_number]["paid_by"] == "bank"
    assert [r["can_refund"] for r in rows if r["invoice_number"] != paid.invoice_number] == [False]
    assert client.get("/internal/users/9999/invoices", headers=internal_headers).status_code == 404


def test_refunds_are_closed_to_customers(client, logged_in_user):
    _, headers = logged_in_user()
    assert client.post("/internal/invoices/1/refund").status_code == 401
    assert client.post("/internal/invoices/1/refund", headers=headers).status_code == 403


# --- proportional refunds and credit notes ---------------------------------


def _backdate(db_session, invoice, days_ago):
    invoice.order.order_date = date.today() - timedelta(days=days_ago)
    db_session.commit()


def test_the_options_show_the_full_and_the_proportional_amount(client, db_session, logged_in_user, internal_headers):
    user, headers = logged_in_user(active=False, end_date=None)
    invoice = _place(client, headers, db_session)  # monthly, 30 days
    _pay_by_bank(client, db_session, invoice, internal_headers)
    _backdate(db_session, invoice, 9)  # 10 days used, today included
    row = client.get(f"/internal/users/{user.id}/invoices", headers=internal_headers).json()[0]
    total = round(float(invoice.amount + invoice.vat_amount), 2)
    assert row["refund_full"] == total
    assert (row["used_days"], row["period_days"]) == (10, 30)
    assert row["refund_proportional"] == round(total * 20 / 30, 2)


def test_a_proportional_refund_gives_back_only_the_unused_share(client, db_session, logged_in_user, internal_headers):
    user, headers = logged_in_user(active=False, end_date=None)
    invoice = _place(client, headers, db_session)
    _pay_by_bank(client, db_session, invoice, internal_headers)
    _backdate(db_session, invoice, 9)
    total = round(float(invoice.amount + invoice.vat_amount), 2)
    body = client.post(f"/internal/invoices/{invoice.id}/refund", json={"mode": "proportional"}, headers=internal_headers).json()
    assert body["amount"] == round(total * 20 / 30, 2)
    db_session.expire_all()
    assert float(db_session.get(Invoice, invoice.id).refund_amount) == body["amount"]
    assert db_session.get(User, user.id).active is False  # the access ends either way
    row = client.get(f"/internal/users/{user.id}/invoices", headers=internal_headers).json()[0]
    assert row["status"] == "refunded" and row["refund_amount"] == body["amount"]


def test_a_card_partial_refund_asks_stripe_for_that_amount(client, db_session, logged_in_user, internal_headers, card_on, fake_stripe_refund):
    _, headers = logged_in_user(active=False, end_date=None)
    invoice = _place(client, headers, db_session)
    _pay_by_card(client, db_session, invoice, "pi_part2")
    _backdate(db_session, invoice, 14)  # 15 of 30 days used
    body = client.post(f"/internal/invoices/{invoice.id}/refund", json={"mode": "proportional"}, headers=internal_headers).json()
    assert fake_stripe_refund[0]["amount"] == round(body["amount"] * 100)
    # Stripe then reports a partial refund: nothing more happens here
    event = {"id": "evt_x", "type": "charge.refunded", "data": {"object": {"payment_intent": "pi_part2", "refunded": False}}}
    assert _signed(client, event).status_code == 200


def test_nothing_proportional_when_the_period_is_used_up_or_has_none(client, db_session, logged_in_user, internal_headers):
    _, headers = logged_in_user(active=False, end_date=None)
    used_up = _place(client, headers, db_session)
    _pay_by_bank(client, db_session, used_up, internal_headers)
    _backdate(db_session, used_up, 40)
    resp = client.post(f"/internal/invoices/{used_up.id}/refund", json={"mode": "proportional"}, headers=internal_headers)
    assert resp.status_code == 400
    db_session.expire_all()
    assert db_session.get(Invoice, used_up.id).refunded_at is None
    assert client.post(f"/internal/invoices/{used_up.id}/refund", json={"mode": "everything"}, headers=internal_headers).status_code == 422
    assert client.post(f"/internal/invoices/{used_up.id}/refund", headers=internal_headers).status_code == 200  # no body: full


def test_the_customer_can_download_a_credit_note_with_negative_amounts(client, db_session, logged_in_user, internal_headers, no_real_email):
    _, headers = logged_in_user(active=False, end_date=None)
    invoice = _place(client, headers, db_session)
    order_id = invoice.order_id
    assert client.get(f"/orders/{order_id}/credit-note.pdf", headers=headers).status_code == 404  # not refunded yet
    _pay_by_bank(client, db_session, invoice, internal_headers)
    no_real_email.reset_mock()
    _refund(client, invoice, internal_headers)
    pdf = client.get(f"/orders/{order_id}/credit-note.pdf", headers=headers)
    assert pdf.status_code == 200 and pdf.headers["content-type"] == "application/pdf"
    text = pdf.content.decode("latin-1")
    assert "CREDIT NOTE" in text and f"CN-{invoice.invoice_number}" in text and "Total credited" in text
    total = f"{float(invoice.amount + invoice.vat_amount):,.2f}"
    assert total in text
    attachment = no_real_email.call_args.kwargs["attachments"][0]
    assert attachment[0] == f"credit-note-CN-{invoice.invoice_number}.pdf" and attachment[1].startswith(b"%PDF")
    _, other = logged_in_user(email="other@example.com")
    assert client.get(f"/orders/{order_id}/credit-note.pdf", headers=other).status_code == 404
