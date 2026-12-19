from datetime import date, timedelta

from app import staff
from app.models import AuditEntry, BankTransaction, Invoice, InvoiceStatus, User


def _log(db_session):
    db_session.commit()
    return db_session.query(AuditEntry).order_by(AuditEntry.id).all()


def _staff(logged_in_user, **overrides):
    user, headers = logged_in_user(is_staff=True, **overrides)
    return user, headers


# --- who may call the back-office endpoints ---------------------------------


def test_staff_login_opens_the_back_office(client, logged_in_user):
    _, headers = _staff(logged_in_user)
    assert client.get("/internal/accounts/lapsed", headers=headers).status_code == 200
    assert client.get("/internal/courses", headers=headers).status_code == 200


def test_a_customer_login_does_not(client, logged_in_user):
    _, headers = logged_in_user()
    resp = client.get("/internal/accounts/lapsed", headers=headers)
    assert resp.status_code == 403
    assert client.get("/internal/users", headers=headers).status_code == 403


def test_no_credentials_or_a_bad_key_is_refused(client):
    assert client.get("/internal/users").status_code == 401
    assert client.get("/internal/users", headers={"x-internal-key": "nope"}).status_code == 403
    assert client.get("/internal/users", headers={"Authorization": "Bearer garbage"}).status_code == 401


def test_the_automation_key_still_works(client, internal_headers):
    assert client.get("/internal/users", headers=internal_headers).status_code == 200


def test_me_says_whether_you_are_staff(client, logged_in_user):
    _, staff_headers = _staff(logged_in_user)
    _, customer_headers = logged_in_user()
    assert client.get("/me", headers=staff_headers).json()["is_staff"] is True
    assert client.get("/me", headers=customer_headers).json()["is_staff"] is False


# --- finding customers and extending a plan ---------------------------------


def test_search_finds_customers_by_part_of_the_email_and_pages(client, internal_headers, make_user):
    for name in ("anna", "annabel", "bob"):
        make_user(email=f"{name}@shop.example")

    found = client.get("/internal/users?q=ANN", headers=internal_headers).json()
    assert found["total"] == 2
    assert [u["email"] for u in found["items"]] == ["anna@shop.example", "annabel@shop.example"]

    page = client.get("/internal/users?limit=2&offset=2", headers=internal_headers).json()
    assert page["total"] == 3
    assert [u["email"] for u in page["items"]] == ["bob@shop.example"]
    # a % in the search text is just text, not a wildcard
    assert client.get("/internal/users?q=%25", headers=internal_headers).json()["total"] == 0


def test_extend_counts_from_today_when_the_plan_has_ended(client, db_session, logged_in_user, make_user):
    customer = make_user(active=False, end_date=date.today() - timedelta(days=40))
    staff_user, headers = _staff(logged_in_user)

    resp = client.post(f"/internal/users/{customer.id}/extend", json={"days": 30}, headers=headers)
    assert resp.status_code == 200
    assert resp.json()["end_date"] == str(date.today() + timedelta(days=30))
    assert resp.json()["active"] is True

    entry = _log(db_session)[-1]
    assert (entry.actor, entry.action, entry.target) == (f"staff:{staff_user.email}", "user.extend", f"user:{customer.id}")


def test_extend_adds_to_a_plan_that_is_still_running(client, db_session, internal_headers, make_user):
    ends = date.today() + timedelta(days=10)
    customer = make_user(end_date=ends)
    resp = client.post(f"/internal/users/{customer.id}/extend", json={"days": 5}, headers=internal_headers)
    assert resp.json()["end_date"] == str(ends + timedelta(days=5))


def test_extend_rejects_silly_input_and_unknown_accounts(client, internal_headers, make_user):
    customer = make_user()
    for days in (0, -3, 367):
        assert client.post(f"/internal/users/{customer.id}/extend", json={"days": days}, headers=internal_headers).status_code == 422
    assert client.post("/internal/users/99999/extend", json={"days": 5}, headers=internal_headers).status_code == 404


# --- the audit log ----------------------------------------------------------


def test_changes_are_logged_with_who_made_them(client, db_session, internal_headers, logged_in_user, make_user):
    customer = make_user()
    staff_user, headers = _staff(logged_in_user)

    client.post(f"/internal/accounts/{customer.id}/deactivate", headers=headers)
    client.post(f"/internal/accounts/{customer.id}/reactivate", headers=internal_headers)

    first, second = _log(db_session)
    assert (first.actor, first.action) == (f"staff:{staff_user.email}", "user.deactivate")
    assert (second.actor, second.action) == ("automation", "user.reactivate")
    assert first.target == f"user:{customer.id}"


def test_a_payment_match_is_logged(client, db_session, internal_headers):
    invoice = Invoice(invoice_number="2026-0001", invoice_date=date.today(), amount=15, vat_amount=3.15, status=InvoiceStatus.unpaid)
    txn = BankTransaction(date=date.today(), counterparty_name="Someone", amount=18.15)
    db_session.add_all([invoice, txn])
    db_session.commit()

    client.post(f"/internal/payments/{txn.id}/match", json={"invoice_id": invoice.id, "source": "manual"}, headers=internal_headers)
    entry = _log(db_session)[-1]
    assert entry.action == "payment.match"
    assert "2026-0001" in entry.detail and "manual" in entry.detail


def test_catalogue_changes_are_logged(client, db_session, logged_in_user):
    _, headers = _staff(logged_in_user)
    course = client.post("/internal/courses", json={"title": "Audited", "level": "beginner", "price": 10}, headers=headers).json()
    lesson = client.post(
        f"/internal/courses/{course['id']}/lessons", json={"title": "L1", "duration_seconds": 60}, headers=headers
    ).json()
    client.patch(f"/internal/lessons/{lesson['id']}", json={"title": "L1b"}, headers=headers)
    client.patch(f"/internal/courses/{course['id']}", json={"status": "live"}, headers=headers)
    client.delete(f"/internal/lessons/{lesson['id']}", headers=headers)  # refused: it is the only lesson of a live course

    actions = [e.action for e in _log(db_session)]
    assert actions == ["course.create", "lesson.create", "lesson.update", "course.update"]
    update = _log(db_session)[3]
    assert update.detail == "status=live"


def test_a_failed_change_leaves_no_log_entry(client, db_session, internal_headers):
    client.post("/internal/accounts/99999/deactivate", headers=internal_headers)
    assert _log(db_session) == []


def test_audit_log_is_read_newest_first_and_pages(client, db_session, internal_headers, make_user):
    customer = make_user()
    for _ in range(3):
        client.post(f"/internal/accounts/{customer.id}/reactivate", headers=internal_headers)
    page = client.get("/internal/audit?limit=2", headers=internal_headers).json()
    assert page["total"] == 3
    assert len(page["items"]) == 2
    assert page["items"][0]["id"] > page["items"][1]["id"]
    assert client.get("/internal/audit?limit=2&offset=2", headers=internal_headers).json()["items"][0]["id"] == 1


# --- granting staff access --------------------------------------------------


def test_grant_and_revoke_from_the_command_line(db_session, make_user, monkeypatch, capsys):
    monkeypatch.setattr(staff, "upgrade_database", lambda: None)
    monkeypatch.setattr(staff, "SessionLocal", lambda: _Session(db_session))
    user = make_user(email="new.staff@shop.example")

    assert staff.main(["x", "grant", "New.Staff@shop.example"]) == 0
    db_session.refresh(user)
    assert user.is_staff is True

    assert staff.main(["x", "revoke", "new.staff@shop.example"]) == 0
    db_session.refresh(user)
    assert user.is_staff is False
    assert [e.action for e in _log(db_session)] == ["staff.grant", "staff.revoke"]

    assert staff.main(["x", "grant", "nobody@shop.example"]) == 1
    assert staff.main(["x", "promote", "a@b.example"]) == 2
    assert db_session.query(User).filter(User.is_staff.is_(True)).count() == 0


class _Session:
    """Lets the command line tool use the test's session, and not close it."""

    def __init__(self, session):
        self._session = session

    def __enter__(self):
        return self._session

    def __exit__(self, *exc):
        return False
