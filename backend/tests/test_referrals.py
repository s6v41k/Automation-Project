from datetime import date, timedelta

from app.billing import settle_invoice
from app.models import Invoice, Order, User


def _code(client, headers):
    resp = client.get("/referrals/me", headers=headers)
    assert resp.status_code == 200
    return resp.json()["code"]


def _buy(client, headers, code):
    return client.post("/orders", json={"product": "monthly", "accept_terms": True, "promo_code": code}, headers=headers)


def _pay(db_session, order_json):
    db_session.commit()
    invoice = db_session.query(Invoice).filter(Invoice.invoice_number == order_json["invoice_number"]).one()
    settle_invoice(db_session, invoice)
    db_session.commit()


def test_everyone_gets_a_stable_invite_code(client, logged_in_user):
    _user, headers = logged_in_user()
    first = client.get("/referrals/me", headers=headers).json()
    assert first["code"].startswith("FRIEND-") and len(first["code"]) == 13
    assert (first["percent_off"], first["reward_days"], first["friends_paid"], first["days_earned"]) == (10, 30, 0, 0)
    assert _code(client, headers) == first["code"]


def test_a_friend_gets_ten_percent_and_the_check_says_so(client, logged_in_user):
    _owner, owner_headers = logged_in_user(email="owner@example.com")
    code = _code(client, owner_headers)
    _friend, headers = logged_in_user(email="friend@example.com")
    check = client.post("/promo/check", json={"code": code.lower(), "product": "monthly"}, headers=headers)
    assert check.status_code == 200 and check.json()["code"] == code and check.json()["percent_off"] == 10
    order = _buy(client, headers, code)
    assert order.status_code == 201 and order.json()["promo_code"] == code and order.json()["discount_amount"] == 1.5


def test_the_owner_cannot_use_their_own_code_and_unknown_codes_fail(client, logged_in_user):
    _user, headers = logged_in_user()
    code = _code(client, headers)
    own = _buy(client, headers, code)
    assert own.status_code == 400 and "own" in own.json()["detail"]
    assert client.post("/promo/check", json={"code": code, "product": "monthly"}, headers=headers).status_code == 400
    assert _buy(client, headers, "FRIEND-ZZZZZZ").status_code == 400


def test_someone_who_already_paid_cannot_use_a_code(client, db_session, logged_in_user):
    _owner, owner_headers = logged_in_user(email="owner@example.com")
    code = _code(client, owner_headers)
    _buyer, headers = logged_in_user(email="old@example.com")
    _pay(db_session, client.post("/orders", json={"product": "monthly", "accept_terms": True}, headers=headers).json())
    late = _buy(client, headers, code)
    assert late.status_code == 400 and "first plan" in late.json()["detail"]


def test_the_owner_is_rewarded_once_when_the_friend_pays(client, db_session, logged_in_user, no_real_email):
    owner, owner_headers = logged_in_user(email="owner@example.com")
    code = _code(client, owner_headers)
    _friend, headers = logged_in_user(email="friend@example.com")
    order = _buy(client, headers, code).json()
    db_session.expire_all()
    assert db_session.get(User, owner.id).end_date != date.today() + timedelta(days=30)  # nothing before payment
    _pay(db_session, order)
    db_session.expire_all()
    owner = db_session.get(User, owner.id)
    assert owner.end_date == date.today() + timedelta(days=30) and owner.active
    invoice = db_session.query(Invoice).filter(Invoice.invoice_number == order["invoice_number"]).one()
    settle_invoice(db_session, invoice)  # a repeated payment event must not pay twice
    db_session.commit()
    db_session.expire_all()
    assert db_session.get(User, owner.id).end_date == date.today() + timedelta(days=30)
    assert client.get("/referrals/me", headers=owner_headers).json()["friends_paid"] == 1
    assert [c.args[0] for c in no_real_email.call_args_list if "friend joined" in c.args[1]] == ["owner@example.com"]


def test_a_running_plan_is_extended_not_replaced(client, db_session, logged_in_user):
    owner, owner_headers = logged_in_user(email="owner@example.com", end_date=date.today() + timedelta(days=10))
    code = _code(client, owner_headers)
    _friend, headers = logged_in_user(email="friend@example.com")
    _pay(db_session, _buy(client, headers, code).json())
    db_session.expire_all()
    assert db_session.get(User, owner.id).end_date == date.today() + timedelta(days=40)


def test_deleting_the_owner_keeps_the_friends_invoice(client, db_session, logged_in_user):
    _owner, owner_headers = logged_in_user(email="owner@example.com")
    code = _code(client, owner_headers)
    _friend, headers = logged_in_user(email="friend@example.com")
    order = _buy(client, headers, code).json()
    assert client.post("/me/delete", json={"password": "correct-password"}, headers=owner_headers).status_code == 200
    db_session.expire_all()
    row = db_session.get(Order, order["id"])
    assert row.referrer_id is None and row.promo_code == code
    _pay(db_session, order)  # paying still works, nobody to reward


def test_cancelling_an_order_with_an_invite_code_works(client, logged_in_user):
    _owner, owner_headers = logged_in_user(email="owner@example.com")
    code = _code(client, owner_headers)
    _friend, headers = logged_in_user(email="friend@example.com")
    order = _buy(client, headers, code).json()
    assert client.post(f"/orders/{order['id']}/cancel", headers=headers).status_code == 200


def _friend_paid(client, db_session, logged_in_user):
    owner, owner_headers = logged_in_user(email="owner@example.com")
    code = _code(client, owner_headers)
    _friend, headers = logged_in_user(email="friend@example.com")
    order = _buy(client, headers, code).json()
    _pay(db_session, order)
    db_session.expire_all()
    assert db_session.get(User, owner.id).end_date == date.today() + timedelta(days=30)
    invoice = db_session.query(Invoice).filter(Invoice.invoice_number == order["invoice_number"]).one()
    return owner, owner_headers, invoice


def test_a_full_refund_takes_the_inviters_reward_back(client, db_session, logged_in_user, no_real_email):
    from app.billing import refund_invoice

    owner, owner_headers, invoice = _friend_paid(client, db_session, logged_in_user)
    refund_invoice(db_session, invoice, "test")
    db_session.commit()
    db_session.expire_all()
    owner = db_session.get(User, owner.id)
    assert owner.end_date == date.today() and owner.active is False
    assert client.get("/referrals/me", headers=owner_headers).json()["friends_paid"] == 0
    assert any("withdrawn" in c.args[1] for c in no_real_email.call_args_list)
    # and the same order can't pay a second reward
    settle_invoice(db_session, db_session.get(Invoice, invoice.id))
    db_session.commit()
    db_session.expire_all()
    assert db_session.get(User, owner.id).end_date == date.today()


def test_a_proportional_refund_keeps_the_reward(client, db_session, logged_in_user):
    from app.billing import refund_invoice

    owner, _headers, invoice = _friend_paid(client, db_session, logged_in_user)
    refund_invoice(db_session, invoice, "test", amount=5.0)
    db_session.commit()
    db_session.expire_all()
    assert db_session.get(User, owner.id).end_date == date.today() + timedelta(days=30)
