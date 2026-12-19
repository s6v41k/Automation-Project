from datetime import date, timedelta

import pytest

from app import team
from app.models import Invoice, TeamInvite, User, utcnow_naive

NEXT_YEAR = date.today() + timedelta(days=365)


@pytest.fixture()
def owner(logged_in_user):
    user, headers = logged_in_user(product="team", end_date=NEXT_YEAR)
    return user, headers


def _invite(client, headers, email):
    return client.post("/team/invites", json={"email": email}, headers=headers)


def _token(db_session, email):
    db_session.commit()
    return db_session.query(TeamInvite).filter(TeamInvite.email == email).one().token


# --- who sees what ----------------------------------------------------------


def test_a_plain_customer_has_no_team(client, logged_in_user):
    _, headers = logged_in_user()
    assert client.get("/team", headers=headers).json()["role"] == "none"
    assert client.get("/team").status_code in (401, 403)


def test_the_buyer_of_a_team_licence_is_the_owner(client, owner):
    _, headers = owner
    body = client.get("/team", headers=headers).json()
    assert body["role"] == "owner"
    assert (body["seats"], body["seats_used"], body["members"], body["invites"]) == (5, 1, [], [])
    assert body["valid_until"] == str(NEXT_YEAR)


def test_paying_for_a_team_order_makes_you_the_owner(client, db_session, logged_in_user, internal_headers):
    user, headers = logged_in_user(active=False)
    order = client.post("/orders", json={"product": "team", "accept_terms": True}, headers=headers).json()
    db_session.commit()
    invoice = db_session.query(Invoice).filter(Invoice.invoice_number == order["invoice_number"]).one()
    assert client.get("/team", headers=headers).json()["role"] == "none"  # unpaid: not yet

    from app.models import BankTransaction

    txn = BankTransaction(date=date.today(), counterparty_name="Buyer", amount=724.79)
    db_session.add(txn)
    db_session.commit()
    client.post(f"/internal/payments/{txn.id}/match", json={"invoice_id": invoice.id}, headers=internal_headers)
    assert client.get("/team", headers=headers).json()["role"] == "owner"
    db_session.refresh(user)
    assert user.product == "team"


def test_products_say_how_many_seats_a_team_licence_has(client):
    products = {p["product"]: p for p in client.get("/products").json()}
    assert products["team"]["seats"] == 5
    assert products["monthly"]["seats"] is None


# --- inviting ---------------------------------------------------------------


def test_invite_sends_an_email_with_a_join_link_and_takes_a_seat(client, owner, no_real_email):
    user, headers = owner
    no_real_email.reset_mock()
    resp = _invite(client, headers, " Colleague@Example.com ")
    assert resp.status_code == 201
    body = resp.json()
    assert body["seats_used"] == 2
    assert [i["email"] for i in body["invites"]] == ["colleague@example.com"]
    to, subject, text = no_real_email.call_args.args
    assert to == "colleague@example.com"
    assert user.email in subject and "/team/join?token=" in text


def test_only_four_colleagues_fit(client, owner):
    _, headers = owner
    for n in range(4):
        assert _invite(client, headers, f"c{n}@example.com").status_code == 201
    full = _invite(client, headers, "c5@example.com")
    assert full.status_code == 409
    assert "5 seats" in full.json()["detail"]


def test_invite_is_refused_for_duplicates_yourself_and_people_on_a_team(client, owner, make_user):
    user, headers = owner
    assert _invite(client, headers, "dup@example.com").status_code == 201
    assert _invite(client, headers, "DUP@example.com").status_code == 409
    assert _invite(client, headers, user.email).status_code == 400
    make_user(email="boss@example.com", product="team")
    assert _invite(client, headers, "boss@example.com").status_code == 409
    assert _invite(client, headers, "not-an-email").status_code == 422


def test_only_an_owner_with_an_active_plan_can_invite(client, logged_in_user):
    _, plain = logged_in_user()
    assert _invite(client, plain, "x@example.com").status_code == 403
    _, lapsed = logged_in_user(product="team", active=False)
    resp = _invite(client, lapsed, "x@example.com")
    assert resp.status_code == 403 and "Renew" in resp.json()["detail"]


def test_cancelling_an_invitation_frees_the_seat(client, owner):
    _, headers = owner
    invite = _invite(client, headers, "gone@example.com").json()["invites"][0]
    after = client.delete(f"/team/invites/{invite['id']}", headers=headers).json()
    assert after["seats_used"] == 1
    assert client.delete(f"/team/invites/{invite['id']}", headers=headers).status_code == 404


def test_an_expired_invitation_no_longer_holds_a_seat(client, db_session, owner):
    _, headers = owner
    _invite(client, headers, "late@example.com")
    db_session.commit()
    db_session.query(TeamInvite).update({"expires_at": utcnow_naive() - timedelta(minutes=1)})
    db_session.commit()
    assert client.get("/team", headers=headers).json()["seats_used"] == 1


# --- joining ----------------------------------------------------------------


def test_preview_shows_who_invited_and_nothing_for_a_bad_token(client, db_session, owner):
    user, headers = owner
    _invite(client, headers, "new@example.com")
    token = _token(db_session, "new@example.com")
    assert client.get(f"/team/invites/{token}").json() == {"owner_email": user.email, "email": "new@example.com"}
    assert client.get("/team/invites/nonsense").status_code == 404


def test_accepting_gives_access_until_the_owners_end_date(client, db_session, owner, logged_in_user):
    boss, headers = owner
    colleague, theirs = logged_in_user(email="colleague@example.com", active=False, end_date=None)
    _invite(client, headers, "colleague@example.com")
    token = _token(db_session, "colleague@example.com")

    resp = client.post("/team/join", json={"token": token}, headers=theirs)
    assert resp.status_code == 200
    assert resp.json()["role"] == "member" and resp.json()["owner_email"] == boss.email

    db_session.commit()
    db_session.refresh(colleague)
    assert colleague.active is True and colleague.end_date == NEXT_YEAR and colleague.team_owner_id == boss.id
    assert [m["email"] for m in client.get("/team", headers=headers).json()["members"]] == ["colleague@example.com"]
    # the link works once
    assert client.post("/team/join", json={"token": token}, headers=theirs).status_code == 404


def test_the_invitation_only_works_for_the_invited_address(client, db_session, owner, logged_in_user):
    _, headers = owner
    _invite(client, headers, "right@example.com")
    token = _token(db_session, "right@example.com")
    _, other = logged_in_user(email="wrong@example.com")
    resp = client.post("/team/join", json={"token": token}, headers=other)
    assert resp.status_code == 403
    assert "right@example.com" in resp.json()["detail"]


def test_cannot_join_when_the_teams_plan_has_ended_or_you_have_a_team(client, db_session, owner, logged_in_user):
    boss, headers = owner
    _invite(client, headers, "a@example.com")
    _invite(client, headers, "b@example.com")
    token_a, token_b = _token(db_session, "a@example.com"), _token(db_session, "b@example.com")

    _, own_team = logged_in_user(email="a@example.com", product="team")
    assert client.post("/team/join", json={"token": token_a}, headers=own_team).status_code == 409

    _, b_headers = logged_in_user(email="b@example.com")
    boss.active = False
    db_session.commit()
    resp = client.post("/team/join", json={"token": token_b}, headers=b_headers)
    assert resp.status_code == 409 and "ended" in resp.json()["detail"]


def test_a_member_cannot_run_a_team(client, db_session, owner, logged_in_user):
    _, headers = owner
    _invite(client, headers, "m@example.com")
    token = _token(db_session, "m@example.com")
    _, theirs = logged_in_user(email="m@example.com")
    client.post("/team/join", json={"token": token}, headers=theirs)
    assert _invite(client, theirs, "x@example.com").status_code == 403


# --- renewing, removing, leaving -------------------------------------------


def _join(client, db_session, headers, logged_in_user, email, **user_fields):
    colleague, theirs = logged_in_user(email=email, active=False, end_date=None, **user_fields)
    _invite(client, headers, email)
    client.post("/team/join", json={"token": _token(db_session, email)}, headers=theirs)
    db_session.commit()
    db_session.refresh(colleague)
    return colleague, theirs


def test_renewing_the_plan_renews_everyone(client, db_session, owner, logged_in_user, internal_headers):
    boss, headers = owner
    colleague, _ = _join(client, db_session, headers, logged_in_user, "c@example.com")
    resp = client.post(f"/internal/users/{boss.id}/extend", json={"days": 30}, headers=internal_headers)
    assert resp.status_code == 200
    db_session.commit()
    db_session.refresh(colleague)
    assert colleague.end_date == NEXT_YEAR + timedelta(days=30)


def test_removing_a_colleague_switches_them_off(client, db_session, owner, logged_in_user):
    _, headers = owner
    colleague, theirs = _join(client, db_session, headers, logged_in_user, "c@example.com")
    resp = client.delete(f"/team/members/{colleague.id}", headers=headers)
    assert resp.status_code == 200 and resp.json()["members"] == []
    db_session.commit()
    db_session.refresh(colleague)
    assert colleague.active is False and colleague.team_owner_id is None
    assert client.get("/team", headers=theirs).json()["role"] == "none"
    assert client.delete(f"/team/members/{colleague.id}", headers=headers).status_code == 404


def test_a_colleague_with_a_longer_plan_of_their_own_keeps_it(client, db_session, owner, logged_in_user):
    _, headers = owner
    later = NEXT_YEAR + timedelta(days=100)
    colleague, theirs = _join(client, db_session, headers, logged_in_user, "c@example.com")
    colleague.end_date = later
    db_session.commit()
    assert client.post("/team/leave", headers=theirs).status_code == 204
    db_session.refresh(colleague)
    assert colleague.active is True and colleague.team_owner_id is None


def test_leaving_frees_the_seat(client, db_session, owner, logged_in_user):
    _, headers = owner
    colleague, theirs = _join(client, db_session, headers, logged_in_user, "c@example.com")
    assert client.post("/team/leave", headers=theirs).status_code == 204
    assert client.get("/team", headers=headers).json()["seats_used"] == 1
    assert client.post("/team/leave", headers=theirs).status_code == 404
    db_session.refresh(colleague)
    assert colleague.active is False


# --- erasing accounts -------------------------------------------------------


def test_deleting_the_owner_unlinks_colleagues_and_drops_invitations(client, db_session, owner, logged_in_user):
    boss, headers = owner
    boss_id = boss.id
    colleague, _ = _join(client, db_session, headers, logged_in_user, "c@example.com")
    _invite(client, headers, "pending@example.com")
    assert client.post("/me/delete", json={"password": "correct-password"}, headers=headers).status_code == 200
    db_session.commit()
    db_session.refresh(colleague)
    assert colleague.team_owner_id is None
    assert db_session.query(TeamInvite).count() == 0
    assert db_session.query(User).filter(User.id == boss_id).first() is None


def test_the_data_export_mentions_the_team(client, db_session, owner, logged_in_user):
    _, headers = owner
    _, theirs = _join(client, db_session, headers, logged_in_user, "c@example.com")
    _invite(client, headers, "pending@example.com")
    owner_part = client.get("/me/export", headers=headers).json()["team"]
    assert owner_part == {"role": "owner", "members": ["c@example.com"], "pending_invitations": ["pending@example.com"]}
    member_part = client.get("/me/export", headers=theirs).json()["team"]
    assert member_part["role"] == "member"


def test_seat_arithmetic(db_session, make_user):
    boss = make_user(product="team")
    assert team.seats_used(db_session, boss) == 1 and team.free_seats(db_session, boss) == 4
