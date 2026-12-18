from app.models import Invoice, InvoiceStatus, Order


def _buy(client, headers, product="yearly"):
    resp = client.post("/orders", json={"product": product, "accept_terms": True}, headers=headers)
    assert resp.status_code == 201
    return resp.json()


def _pdf(client, headers, order):
    return client.get(f"/orders/{order['id']}/invoice.pdf", headers=headers)


def test_owner_can_download_the_invoice_pdf(client, logged_in_user):
    _user, headers = logged_in_user()
    order = _buy(client, headers, "yearly")

    resp = _pdf(client, headers, order)

    assert resp.status_code == 200
    assert resp.headers["content-type"] == "application/pdf"
    assert resp.headers["content-disposition"] == f'attachment; filename="invoice-{order["invoice_number"]}.pdf"'
    assert "no-store" in resp.headers["cache-control"]
    assert resp.content.startswith(b"%PDF")
    assert resp.content.rstrip().endswith(b"%%EOF")


def test_pdf_shows_the_same_numbers_as_the_order(client, logged_in_user):
    _user, headers = logged_in_user(email="billme@example.com")
    order = _buy(client, headers, "yearly")  # 149.00 + 31.29 VAT = 180.29

    body = _pdf(client, headers, order).content
    for expected in (order["invoice_number"], "149.00", "31.29", "180.29", "VAT 21%", "billme@example.com", "Yearly plan"):
        assert expected.encode() in body, expected
    assert b"PAYMENT DUE" in body
    assert b"does not renew automatically" in body


def test_paid_invoice_says_paid_and_has_no_payment_instructions(client, logged_in_user, db_session):
    _user, headers = logged_in_user()
    order = _buy(client, headers, "monthly")
    invoice = db_session.query(Invoice).filter_by(invoice_number=order["invoice_number"]).one()
    invoice.status = InvoiceStatus.paid
    db_session.commit()

    body = _pdf(client, headers, order).content
    assert b"(PAID)" in body
    assert b"PAYMENT DUE" not in body
    assert b"Reference" not in body


def test_unpaid_invoice_shows_the_payment_reference(client, logged_in_user, monkeypatch):
    monkeypatch.setattr("app.invoice_pdf.PAYMENT_IBAN", "BE68 5390 0754 7034")
    _user, headers = logged_in_user()
    order = _buy(client, headers, "monthly")
    body = _pdf(client, headers, order).content
    assert b"BE68 5390 0754 7034" in body
    assert order["invoice_number"].encode() in body


def test_seller_details_are_printed_only_when_configured(client, logged_in_user, monkeypatch):
    _user, headers = logged_in_user()
    order = _buy(client, headers)
    assert b"VAT BE" not in _pdf(client, headers, order).content

    monkeypatch.setattr("app.invoice_pdf.COMPANY_VAT_NUMBER", "BE0123456789")
    monkeypatch.setattr("app.invoice_pdf.COMPANY_ADDRESS", ["Korenmarkt 1", "9000 Gent"])
    body = _pdf(client, headers, order).content
    assert b"VAT BE0123456789" in body
    assert b"9000 Gent" in body


def test_other_users_cannot_download_it(client, logged_in_user):
    _owner, owner_headers = logged_in_user()
    order = _buy(client, owner_headers)
    _other, other_headers = logged_in_user()
    assert _pdf(client, other_headers, order).status_code == 404


def test_download_needs_login(client):
    assert client.get("/orders/1/invoice.pdf").status_code == 401


def test_unknown_order_is_404(client, logged_in_user):
    _user, headers = logged_in_user()
    assert client.get("/orders/9999/invoice.pdf", headers=headers).status_code == 404


def test_cancelled_order_has_no_invoice(client, logged_in_user):
    _user, headers = logged_in_user()
    order = _buy(client, headers)
    assert client.post(f"/orders/{order['id']}/cancel", headers=headers).status_code == 200
    assert _pdf(client, headers, order).status_code == 409


def test_unusual_characters_in_the_name_dont_break_the_pdf(client, logged_in_user, db_session):
    _user, headers = logged_in_user()
    order = _buy(client, headers)
    row = db_session.get(Order, order["id"])
    row.company = "Zażółć Ünïcode 株式会社 \u20ac"
    db_session.commit()
    resp = _pdf(client, headers, order)
    assert resp.status_code == 200
    assert resp.content.startswith(b"%PDF")


def test_confirmation_email_carries_the_invoice(client, logged_in_user, no_real_email):
    _user, headers = logged_in_user()
    no_real_email.reset_mock()
    order = _buy(client, headers, "single")

    (filename, content, mime), = no_real_email.call_args.kwargs["attachments"]
    assert filename == f"invoice-{order['invoice_number']}.pdf"
    assert mime == "application/pdf"
    assert content.startswith(b"%PDF")
    assert "attached" in no_real_email.call_args.args[2]


def test_order_and_email_survive_a_pdf_failure(client, logged_in_user, no_real_email, monkeypatch):
    def boom(*_args):
        raise RuntimeError("renderer broke")

    monkeypatch.setattr("app.routers.orders.render_invoice_pdf", boom)
    _user, headers = logged_in_user()
    no_real_email.reset_mock()

    resp = client.post("/orders", json={"product": "single", "accept_terms": True}, headers=headers)

    assert resp.status_code == 201
    assert no_real_email.call_args.kwargs["attachments"] is None
    assert "attached" not in no_real_email.call_args.args[2]
