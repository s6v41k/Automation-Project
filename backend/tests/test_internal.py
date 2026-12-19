from datetime import date, timedelta

from app.models import BankTransaction, Invoice, InvoiceStatus


def _make_invoice(db_session, **overrides):
    defaults = {
        "invoice_number": f"INV-{id(overrides)}",
        "order_id": None,
        "invoice_date": date.today(),
        "amount": 100.0,
        "vat_amount": 21.0,
        "status": InvoiceStatus.unpaid,
    }
    defaults.update(overrides)
    invoice = Invoice(**defaults)
    db_session.add(invoice)
    db_session.commit()
    db_session.refresh(invoice)
    return invoice


def _make_transaction(db_session, **overrides):
    defaults = {
        "date": date.today(),
        "counterparty_name": "Some Customer",
        "amount": 100.0,
        "remark": None,
        "matched_invoice_id": None,
    }
    defaults.update(overrides)
    txn = BankTransaction(**defaults)
    db_session.add(txn)
    db_session.commit()
    db_session.refresh(txn)
    return txn


# -- auth guard on the whole /internal router --------------------------------


def test_internal_route_without_key_header_is_rejected(client):
    resp = client.get("/internal/accounts/expiring")

    assert resp.status_code == 401  # neither the key nor a staff login


def test_internal_route_with_wrong_key_is_forbidden(client):
    resp = client.get("/internal/accounts/expiring", headers={"x-internal-key": "wrong"})

    assert resp.status_code == 403


def test_internal_route_with_correct_key_succeeds(client, internal_headers):
    resp = client.get("/internal/accounts/expiring", headers=internal_headers)

    assert resp.status_code == 200


# -- accounts -----------------------------------------------------------------


def test_accounts_expiring_filters_active_and_window(client, internal_headers, make_user):
    today = date.today()
    make_user(email="soon@example.com", active=True, end_date=today + timedelta(days=5))
    make_user(email="far@example.com", active=True, end_date=today + timedelta(days=60))
    make_user(email="inactive@example.com", active=False, end_date=today + timedelta(days=5))
    make_user(email="no-end-date@example.com", active=True, end_date=None)

    resp = client.get("/internal/accounts/expiring?within_days=30", headers=internal_headers)

    assert resp.status_code == 200
    emails = {a["email"] for a in resp.json()}
    assert emails == {"soon@example.com"}


def test_accounts_lapsed_respects_grace_period(client, internal_headers, make_user):
    today = date.today()
    # GRACE_PERIOD_DAYS is set to 5 in tests/conftest.py.
    make_user(email="just-lapsed@example.com", active=True, end_date=today - timedelta(days=10))
    make_user(email="within-grace@example.com", active=True, end_date=today - timedelta(days=2))
    make_user(email="still-live@example.com", active=True, end_date=today + timedelta(days=10))

    resp = client.get("/internal/accounts/lapsed", headers=internal_headers)

    assert resp.status_code == 200
    emails = {a["email"] for a in resp.json()}
    assert emails == {"just-lapsed@example.com"}


def test_deactivate_account_success(client, internal_headers, make_user):
    user = make_user(active=True)

    resp = client.post(f"/internal/accounts/{user.id}/deactivate", headers=internal_headers)

    assert resp.status_code == 200
    assert resp.json()["active"] is False


def test_deactivate_account_missing_404(client, internal_headers):
    resp = client.post("/internal/accounts/999999/deactivate", headers=internal_headers)

    assert resp.status_code == 404


def test_reactivate_account_success(client, internal_headers, make_user):
    user = make_user(active=False)

    resp = client.post(f"/internal/accounts/{user.id}/reactivate", headers=internal_headers)

    assert resp.status_code == 200
    assert resp.json()["active"] is True


# -- payments / matching -------------------------------------------------------


def test_payments_unmatched_excludes_already_matched(client, internal_headers, db_session):
    invoice = _make_invoice(db_session)
    _make_transaction(db_session, matched_invoice_id=None)
    _make_transaction(db_session, matched_invoice_id=invoice.id)

    resp = client.get("/internal/payments/unmatched", headers=internal_headers)

    assert resp.status_code == 200
    assert len(resp.json()) == 1


def test_payment_candidates_filters_by_date_amount_and_status(client, internal_headers, db_session):
    today = date.today()
    txn = _make_transaction(db_session, date=today, amount=100.0)

    in_window_and_amount = _make_invoice(
        db_session, invoice_number="A", invoice_date=today, amount=102.0, status=InvoiceStatus.unpaid
    )
    _make_invoice(
        db_session, invoice_number="B", invoice_date=today - timedelta(days=30), amount=100.0
    )  # outside date window
    _make_invoice(db_session, invoice_number="C", invoice_date=today, amount=200.0)  # outside amount tolerance
    _make_invoice(
        db_session, invoice_number="D", invoice_date=today, amount=100.0, status=InvoiceStatus.paid
    )  # already paid

    resp = client.get(f"/internal/payments/{txn.id}/candidates", headers=internal_headers)

    assert resp.status_code == 200
    numbers = {c["invoice_number"] for c in resp.json()}
    assert numbers == {in_window_and_amount.invoice_number}


def test_payment_candidates_missing_transaction_404(client, internal_headers):
    resp = client.get("/internal/payments/999999/candidates", headers=internal_headers)

    assert resp.status_code == 404


def test_match_payment_marks_invoice_paid(client, internal_headers, db_session):
    invoice = _make_invoice(db_session, status=InvoiceStatus.unpaid)
    txn = _make_transaction(db_session)

    resp = client.post(
        f"/internal/payments/{txn.id}/match", json={"invoice_id": invoice.id}, headers=internal_headers
    )

    assert resp.status_code == 200
    # db_session's connection is still holding the read snapshot from the
    # _make_invoice/_make_transaction setup above; commit() ends it so the
    # refresh below actually sees what the API call just wrote.
    db_session.commit()
    db_session.refresh(invoice)
    db_session.refresh(txn)
    assert invoice.status == InvoiceStatus.paid
    assert txn.matched_invoice_id == invoice.id


def test_match_payment_keeps_mismatched_status(client, internal_headers, db_session):
    invoice = _make_invoice(db_session, status=InvoiceStatus.mismatched)
    txn = _make_transaction(db_session)

    client.post(f"/internal/payments/{txn.id}/match", json={"invoice_id": invoice.id}, headers=internal_headers)

    db_session.commit()
    db_session.refresh(invoice)
    assert invoice.status == InvoiceStatus.mismatched


def test_match_payment_missing_transaction_404(client, internal_headers, db_session):
    invoice = _make_invoice(db_session)

    resp = client.post(
        "/internal/payments/999999/match", json={"invoice_id": invoice.id}, headers=internal_headers
    )

    assert resp.status_code == 404


def test_match_payment_missing_invoice_404(client, internal_headers, db_session):
    txn = _make_transaction(db_session)

    resp = client.post(f"/internal/payments/{txn.id}/match", json={"invoice_id": 999999}, headers=internal_headers)

    assert resp.status_code == 404
