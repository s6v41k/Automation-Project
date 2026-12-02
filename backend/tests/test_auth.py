def test_login_success(client, make_user):
    make_user(email="alice@example.com")

    resp = client.post("/auth/login", json={"email": "alice@example.com", "password": "correct-password"})

    assert resp.status_code == 200
    body = resp.json()
    assert body["token_type"] == "bearer"
    assert body["access_token"]


def test_login_wrong_password(client, make_user):
    make_user(email="alice@example.com")

    resp = client.post("/auth/login", json={"email": "alice@example.com", "password": "wrong-password"})

    assert resp.status_code == 401


def test_login_unknown_email(client):
    resp = client.post("/auth/login", json={"email": "ghost@example.com", "password": "whatever"})

    assert resp.status_code == 401


def test_login_inactive_account_rejected(client, make_user):
    make_user(email="lapsed@example.com", active=False)

    resp = client.post("/auth/login", json={"email": "lapsed@example.com", "password": "correct-password"})

    assert resp.status_code == 401


def test_me_requires_token(client):
    resp = client.get("/me")

    assert resp.status_code == 403


def test_me_rejects_garbage_token(client):
    resp = client.get("/me", headers={"Authorization": "Bearer not-a-real-token"})

    assert resp.status_code == 401


def test_me_returns_current_user(client, make_user):
    make_user(email="bob@example.com", product="starter")
    login = client.post("/auth/login", json={"email": "bob@example.com", "password": "correct-password"})
    token = login.json()["access_token"]

    resp = client.get("/me", headers={"Authorization": f"Bearer {token}"})

    assert resp.status_code == 200
    assert resp.json()["email"] == "bob@example.com"
    assert resp.json()["product"] == "starter"
