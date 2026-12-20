from datetime import date

import pytest

from app import staff
from app.models import AuditEntry, BankTransaction, Invoice, InvoiceStatus, Order, User
from tests.test_staff import _Session


@pytest.fixture()
def support(logged_in_user):
    return logged_in_user(is_staff=True, staff_role="support")


@pytest.fixture()
def admin(logged_in_user):
    return logged_in_user(is_staff=True, staff_role="admin")


# What support may do: look after customers.
def test_support_can_read_and_look_after_customers(client, support, make_user):
    _user, headers = support
    customer = make_user(email="someone@example.com")
    assert client.get("/internal/users", headers=headers).status_code == 200
    assert client.get(f"/internal/users/{customer.id}/invoices", headers=headers).status_code == 200
    assert client.get("/internal/courses", headers=headers).status_code == 200
    assert client.get("/internal/promos", headers=headers).status_code == 200
    assert client.get("/internal/audit", headers=headers).status_code == 200
    assert client.post(f"/internal/users/{customer.id}/extend", json={"days": 7}, headers=headers).status_code == 200
    assert client.post(f"/internal/accounts/{customer.id}/deactivate", headers=headers).status_code == 200
    assert client.post("/internal/reminders/continue?dry_run=true", headers=headers).status_code == 200
    assert client.get("/internal/reviews", headers=headers).status_code == 200


# What only an admin may do.
def test_support_cannot_change_the_catalogue_or_promos(client, support, internal_headers):
    _, headers = support
    course = client.post("/internal/courses", json={"title": "Real course", "level": "beginner", "price": 10}, headers=internal_headers).json()
    lesson = client.post(f"/internal/courses/{course['id']}/lessons", json={"title": "L", "duration_seconds": 60}, headers=internal_headers).json()
    attempts = [
        client.post("/internal/courses", json={"title": "Nope nope", "level": "beginner", "price": 1}, headers=headers),
        client.patch(f"/internal/courses/{course['id']}", json={"status": "live"}, headers=headers),
        client.post(f"/internal/courses/{course['id']}/lessons", json={"title": "L2", "duration_seconds": 5}, headers=headers),
        client.patch(f"/internal/lessons/{lesson['id']}", json={"title": "Changed"}, headers=headers),
        client.post(f"/internal/lessons/{lesson['id']}/move?direction=down", headers=headers),
        client.delete(f"/internal/lessons/{lesson['id']}", headers=headers),
        client.post("/internal/promos", json={"code": "FREEBIE", "percent_off": 50}, headers=headers),
        client.patch("/internal/promos/1", json={"active": False}, headers=headers),
    ]
    assert [r.status_code for r in attempts] == [403] * len(attempts)
    assert "admin" in attempts[0].json()["detail"]


def test_support_cannot_match_payments_or_refund(client, db_session, support, internal_headers):
    _, headers = support
    txn = BankTransaction(date=date.today(), counterparty_name="X", amount=10)
    invoice = Invoice(invoice_number="2026-R001", invoice_date=date.today(), amount=10, vat_amount=2.1, status=InvoiceStatus.paid)
    db_session.add_all([txn, invoice])
    db_session.commit()
    assert client.post(f"/internal/payments/{txn.id}/match", json={"invoice_id": invoice.id}, headers=headers).status_code == 403
    assert client.post(f"/internal/invoices/{invoice.id}/refund", headers=headers).status_code == 403
    db_session.refresh(invoice)
    assert invoice.refunded_at is None


def test_admins_and_the_automation_can(client, admin, internal_headers):
    _, headers = admin
    for h in (headers, internal_headers):
        assert client.post("/internal/courses", json={"title": "Fine course", "level": "beginner", "price": 5}, headers=h).status_code == 201


def test_me_reports_the_role_only_for_staff(client, support, logged_in_user):
    _, headers = support
    assert client.get("/me", headers=headers).json()["staff_role"] == "support"
    _, plain = logged_in_user(email="plain@example.com")
    body = client.get("/me", headers=plain).json()
    assert body["is_staff"] is False and body["staff_role"] is None


def test_existing_staff_default_to_admin(db_session, make_user):
    user = make_user(is_staff=True)
    assert user.staff_role == "admin"


def test_the_command_line_sets_the_role(db_session, make_user, monkeypatch):
    monkeypatch.setattr(staff, "upgrade_database", lambda: None)
    monkeypatch.setattr(staff, "SessionLocal", lambda: _Session(db_session))
    user = make_user(email="helper@shop.example")
    assert staff.main(["x", "grant", "helper@shop.example", "support"]) == 0
    db_session.refresh(user)
    assert (user.is_staff, user.staff_role) == (True, "support")
    assert staff.main(["x", "grant", "helper@shop.example"]) == 0  # no role given: admin
    db_session.refresh(user)
    assert user.staff_role == "admin"
    assert staff.main(["x", "grant", "helper@shop.example", "boss"]) == 2
    assert db_session.query(User).filter(User.staff_role == "boss").count() == 0


# Erasing a customer's account.
def test_admin_can_erase_a_customer_but_keeps_the_invoices(client, db_session, admin, make_user):
    _, headers = admin
    customer = make_user(email="gone@example.com")
    order = Order(
        user_id=customer.id, customer_name="Gone", email="gone@example.com", product="pro", price=10, order_date=date.today()
    )
    db_session.add(order)
    db_session.commit()
    customer_id, order_id = customer.id, order.id

    assert client.delete(f"/internal/users/{customer_id}", headers=headers).status_code == 204

    db_session.expire_all()
    assert db_session.get(User, customer_id) is None
    assert db_session.get(Order, order_id).user_id is None  # invoices stay, detached
    entry = db_session.query(AuditEntry).filter(AuditEntry.action == "user.delete").one()
    assert entry.target == f"user:{customer_id}"
    assert "gone@example.com" not in (entry.detail or "")


def test_only_a_signed_in_admin_can_erase_an_account(client, support, internal_headers, make_user):
    customer = make_user(email="kept@example.com")
    _, support_headers = support
    assert client.delete(f"/internal/users/{customer.id}", headers=support_headers).status_code == 403
    # the automation key is an admin, but this is a decision for a person
    assert client.delete(f"/internal/users/{customer.id}", headers=internal_headers).status_code == 403


def test_staff_accounts_and_unknown_ids_are_not_erased(client, admin, make_user):
    _, headers = admin
    colleague = make_user(email="colleague@example.com", is_staff=True, staff_role="support")
    assert client.delete(f"/internal/users/{colleague.id}", headers=headers).status_code == 409
    assert client.delete("/internal/users/999999", headers=headers).status_code == 404
