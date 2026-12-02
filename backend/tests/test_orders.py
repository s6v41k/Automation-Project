from app.models import Order


def test_list_products_returns_fixed_price_list(client):
    resp = client.get("/products")

    assert resp.status_code == 200
    products = {p["product"]: p["price"] for p in resp.json()}
    assert products == {"single": 39.00, "monthly": 15.00, "yearly": 149.00, "team": 599.00}


def test_my_orders_requires_auth(client):
    resp = client.get("/orders/me")

    assert resp.status_code == 403


def test_my_orders_empty_for_new_user(client, logged_in_user):
    _user, headers = logged_in_user(email="noorders@example.com")

    resp = client.get("/orders/me", headers=headers)

    assert resp.status_code == 200
    assert resp.json() == []


def test_create_order_creates_order_and_unpaid_invoice(client, logged_in_user, db_session):
    user, headers = logged_in_user(email="buyer@example.com")

    resp = client.post("/orders", json={"product": "monthly"}, headers=headers)

    assert resp.status_code == 201
    body = resp.json()
    assert body["product"] == "monthly"
    assert body["price"] == 15.00
    assert body["invoice_status"] == "unpaid"

    db_session.commit()
    order = db_session.query(Order).filter(Order.id == body["id"]).one()
    assert order.user_id == user.id
    assert len(order.invoices) == 1
    assert order.invoices[0].amount == 15.00
    assert round(float(order.invoices[0].vat_amount), 2) == round(15.00 * 0.21, 2)


def test_create_order_sends_confirmation_email(client, logged_in_user, no_real_email):
    _user, headers = logged_in_user(email="confirmme@example.com")
    no_real_email.reset_mock()  # logging in already sent one OTP email

    resp = client.post("/orders", json={"product": "single"}, headers=headers)

    assert resp.status_code == 201
    no_real_email.assert_called_once()
    (to, subject, _body), _kwargs = no_real_email.call_args
    assert to == "confirmme@example.com"
    assert "order" in subject.lower()


def test_create_order_rejects_unknown_product(client, logged_in_user):
    _user, headers = logged_in_user(email="badproduct@example.com")

    resp = client.post("/orders", json={"product": "lifetime-ultra"}, headers=headers)

    assert resp.status_code == 400


def test_my_orders_lists_created_order(client, logged_in_user):
    _user, headers = logged_in_user(email="lister@example.com")
    client.post("/orders", json={"product": "yearly"}, headers=headers)

    resp = client.get("/orders/me", headers=headers)

    assert resp.status_code == 200
    assert len(resp.json()) == 1
    assert resp.json()[0]["product"] == "yearly"


def test_paying_order_invoice_activates_and_extends_user(client, logged_in_user, internal_headers, db_session):
    from datetime import date, timedelta

    from app.models import BankTransaction, User

    user, headers = logged_in_user(email="getpaid@example.com")
    order_resp = client.post("/orders", json={"product": "monthly"}, headers=headers)
    order_id = order_resp.json()["id"]

    db_session.commit()
    order = db_session.query(Order).filter(Order.id == order_id).one()
    invoice = order.invoices[0]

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
