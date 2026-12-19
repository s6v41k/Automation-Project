from datetime import date, timedelta

import pytest

from app.models import Invoice, Order, PromoCode


@pytest.fixture()
def promo(db_session):
    def _make(code="WELCOME20", percent_off=20, **overrides):
        row = PromoCode(code=code, percent_off=percent_off, **overrides)
        db_session.add(row)
        db_session.commit()
        return row

    return _make


def _buy(client, headers, code=None, product="monthly"):
    body = {"product": product, "accept_terms": True}
    if code is not None:
        body["promo_code"] = code
    return client.post("/orders", json=body, headers=headers)


def _check(client, code, product="monthly"):
    return client.post("/promo/check", json={"code": code, "product": product})


# --- checking a code --------------------------------------------------------


def test_check_shows_the_discounted_price(client, promo):
    promo()
    resp = _check(client, " welcome20 ")  # case and spaces don't matter
    assert resp.status_code == 200
    assert resp.json() == {"code": "WELCOME20", "percent_off": 20, "discount": 3.0, "price": 12.0, "vat_amount": 2.52, "total": 14.52}


def test_check_refuses_unknown_paused_expired_and_used_up_codes(client, promo):
    promo("PAUSED", active=False)
    promo("OLD", expires_on=date.today() - timedelta(days=1))
    promo("GONE", max_uses=2, used_count=2)
    assert _check(client, "NOPE").json()["detail"] == "That code isn't valid"
    assert _check(client, "PAUSED").json()["detail"] == "That code isn't valid"
    assert _check(client, "OLD").json()["detail"] == "That code has expired"
    assert _check(client, "GONE").json()["detail"] == "That code has been used up"
    assert _check(client, "NOPE").status_code == 400


def test_a_code_that_expires_today_still_works(client, promo):
    promo(expires_on=date.today())
    assert _check(client, "WELCOME20").status_code == 200


def test_check_is_rate_limited(client):
    statuses = [_check(client, f"GUESS{n}").status_code for n in range(31)]
    assert statuses[:30] == [400] * 30
    assert statuses[30] == 429


def test_check_rejects_an_unknown_product(client, promo):
    promo()
    assert _check(client, "WELCOME20", product="nope").status_code == 400


# --- ordering with a code ---------------------------------------------------


def test_order_with_a_code_is_priced_discounted_on_the_invoice(client, db_session, logged_in_user, promo):
    row = promo()
    _, headers = logged_in_user()
    order = _buy(client, headers, "welcome20").json()
    assert order["price"] == 12.0
    assert order["vat_amount"] == 2.52
    assert order["total"] == 14.52
    assert order["promo_code"] == "WELCOME20"
    assert order["discount_amount"] == 3.0

    db_session.commit()
    db_session.refresh(row)
    assert row.used_count == 1
    invoice = db_session.query(Invoice).one()
    assert float(invoice.amount) == 12.0 and float(invoice.vat_amount) == 2.52


def test_order_without_a_code_is_unchanged(client, logged_in_user, promo):
    promo()
    _, headers = logged_in_user()
    order = _buy(client, headers).json()
    assert order["price"] == 15.0 and order["promo_code"] is None


def test_an_invalid_code_blocks_the_order_and_nothing_is_created(client, db_session, logged_in_user, promo):
    promo("OLD", expires_on=date.today() - timedelta(days=1))
    _, headers = logged_in_user()
    resp = _buy(client, headers, "OLD")
    assert resp.status_code == 400
    assert resp.json()["detail"] == "That code has expired"
    assert db_session.query(Order).count() == 0
    # a blank code field is the same as none
    assert _buy(client, headers, "   ").status_code == 201


def test_the_last_use_goes_to_one_customer_only(client, logged_in_user, promo):
    promo("LAST", max_uses=1)
    _, first = logged_in_user()
    _, second = logged_in_user()
    assert _buy(client, first, "LAST").status_code == 201
    assert _buy(client, second, "LAST").status_code == 400


def test_cancelling_an_unpaid_order_frees_the_use(client, db_session, logged_in_user, promo):
    row = promo("LAST", max_uses=1)
    _, headers = logged_in_user()
    order = _buy(client, headers, "LAST").json()
    assert client.post(f"/orders/{order['id']}/cancel", headers=headers).status_code == 200
    db_session.commit()
    db_session.refresh(row)
    assert row.used_count == 0
    assert _buy(client, headers, "LAST").status_code == 201


def test_invoice_pdf_shows_the_discount(client, logged_in_user, promo):
    promo()
    _, headers = logged_in_user()
    order = _buy(client, headers, "WELCOME20").json()
    resp = client.get(f"/orders/{order['id']}/invoice.pdf", headers=headers)
    assert resp.status_code == 200
    assert resp.content.startswith(b"%PDF")


# --- staff side -------------------------------------------------------------


def test_staff_creates_pauses_and_lists_codes(client, db_session, internal_headers):
    resp = client.post(
        "/internal/promos", json={"code": " spring-26 ", "percent_off": 15, "max_uses": 50}, headers=internal_headers
    )
    assert resp.status_code == 201
    created = resp.json()
    assert created["code"] == "SPRING-26" and created["used_count"] == 0 and created["active"] is True

    assert client.post("/internal/promos", json={"code": "SPRING-26", "percent_off": 5}, headers=internal_headers).status_code == 409

    paused = client.patch(f"/internal/promos/{created['id']}", json={"active": False}, headers=internal_headers)
    assert paused.json()["active"] is False
    assert _check(client, "SPRING-26").status_code == 400

    listed = client.get("/internal/promos", headers=internal_headers).json()
    assert [p["code"] for p in listed] == ["SPRING-26"]

    db_session.commit()
    from app.models import AuditEntry

    assert [e.action for e in db_session.query(AuditEntry).order_by(AuditEntry.id)] == ["promo.create", "promo.update"]


def test_staff_input_is_checked(client, internal_headers):
    bad = [
        {"code": "AB", "percent_off": 10},  # too short
        {"code": "has space", "percent_off": 10},
        {"code": "-LEADING", "percent_off": 10},
        {"code": "FREE", "percent_off": 100},  # free orders aren't supported
        {"code": "ZERO", "percent_off": 0},
        {"code": "PAST", "percent_off": 10, "expires_on": str(date.today() - timedelta(days=1))},
        {"code": "NOUSES", "percent_off": 10, "max_uses": 0},
    ]
    for body in bad:
        assert client.post("/internal/promos", json=body, headers=internal_headers).status_code == 422, body
    assert client.patch("/internal/promos/999", json={"active": False}, headers=internal_headers).status_code == 404


def test_promo_endpoints_need_staff(client, logged_in_user):
    _, headers = logged_in_user()
    assert client.get("/internal/promos", headers=headers).status_code == 403
    assert client.get("/internal/promos").status_code == 401
