import csv
import io
from datetime import date, datetime

from app.models import AuditEntry, Invoice, InvoiceStatus, Order


def _order(db_session, name="Anna de Vries", **over):
    order = Order(customer_name=name, email="anna@example.com", company="Vries BV", vat_number="BE0123456789", country="Belgium",
                  product="monthly", price=15, order_date=date(2026, 12, 3)) 
    for key, value in over.items():
        setattr(order, key, value)
    db_session.add(order)
    db_session.flush()
    return order


def _invoice(db_session, number, day, status=InvoiceStatus.paid, **over):
    order = _order(db_session, **over.pop("order", {}))
    invoice = Invoice(invoice_number=number, order_id=order.id, invoice_date=day, amount=15, vat_amount=3.15, status=status, **over)
    db_session.add(invoice)
    db_session.commit()
    return invoice


def _rows(response):
    assert response.status_code == 200
    return list(csv.DictReader(io.StringIO(response.text.lstrip("\ufeff"))))


def test_one_months_invoices_with_the_amounts_split_out(client, db_session, internal_headers):
    _invoice(db_session, "2026-0001", date(2026, 12, 3))
    _invoice(db_session, "2026-0002", date(2026, 11, 30))  # last month: not in it
    response = client.get("/internal/exports/invoices.csv?month=2026-12", headers=internal_headers)
    assert "loopcasts-invoices-2026-12.csv" in response.headers["content-disposition"]
    rows = _rows(response)
    assert [r["number"] for r in rows] == ["2026-0001"]
    row = rows[0]
    assert (row["document"], row["net"], row["vat"], row["total"], row["status"], row["paid_by"]) == ("invoice", "15.00", "3.15", "18.15", "paid", "bank")
    assert (row["company"], row["vat_number"], row["country"]) == ("Vries BV", "BE0123456789", "Belgium")


def test_a_refund_adds_a_credit_note_row_in_the_month_it_was_made(client, db_session, internal_headers):
    _invoice(db_session, "2026-0003", date(2026, 11, 20), refunded_at=datetime(2026, 12, 5, 10), refund_amount=9.075, stripe_payment_intent="pi_1")
    december = _rows(client.get("/internal/exports/invoices.csv?month=2026-12", headers=internal_headers))
    assert [(r["document"], r["number"], r["refers_to"]) for r in december] == [("credit_note", "CN-2026-0003", "2026-0003")]
    note = december[0]
    assert (note["date"], note["net"], note["paid_by"]) == ("2026-12-05", "-7.50", "card")
    assert note["total"] in ("-9.07", "-9.08") and round(float(note["net"]) + float(note["vat"]), 2) == float(note["total"])
    november = _rows(client.get("/internal/exports/invoices.csv?month=2026-11", headers=internal_headers))
    assert [(r["document"], r["status"]) for r in november] == [("invoice", "refunded")]


def test_spreadsheet_formulas_in_names_are_neutralised(client, db_session, internal_headers):
    _invoice(db_session, "2026-0004", date(2026, 12, 9), order={"customer_name": '=HYPERLINK("http://evil.example","x")'})
    row = _rows(client.get("/internal/exports/invoices.csv?month=2026-12", headers=internal_headers))[0]
    assert row["customer"].startswith("'=")


def test_bad_month_is_rejected_and_the_download_is_audited(client, db_session, internal_headers):
    for month in ("2026-13", "december", "2026-1", ""):
        assert client.get(f"/internal/exports/invoices.csv?month={month}", headers=internal_headers).status_code == 422
    client.get("/internal/exports/invoices.csv?month=2026-12", headers=internal_headers)
    assert db_session.query(AuditEntry).filter(AuditEntry.action == "export.invoices").count() == 1


def test_admins_only(client, logged_in_user):
    _, support = logged_in_user(is_staff=True, staff_role="support")
    _, plain = logged_in_user(email="plain@example.com")
    assert client.get("/internal/exports/invoices.csv?month=2026-12").status_code == 401
    assert client.get("/internal/exports/invoices.csv?month=2026-12", headers=support).status_code == 403
    assert client.get("/internal/exports/invoices.csv?month=2026-12", headers=plain).status_code == 403
