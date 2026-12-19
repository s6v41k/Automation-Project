import pytest

from app.models import AuditEntry

MCP_KEY = "mcp-key-for-tests-0123456789"


@pytest.fixture()
def mcp(monkeypatch):
    monkeypatch.setattr("app.deps.MCP_API_KEY", MCP_KEY)
    return {"x-internal-key": MCP_KEY}


def test_the_mcp_key_reads_and_runs_what_support_may(client, db_session, mcp, make_user):
    user = make_user()
    assert client.get("/internal/accounts/lapsed", headers=mcp).status_code == 200
    assert client.post(f"/internal/accounts/{user.id}/deactivate", headers=mcp).status_code == 200
    db_session.expire_all()
    entry = db_session.query(AuditEntry).order_by(AuditEntry.id.desc()).first()
    assert entry.actor == "mcp"


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("post", "/internal/payments/1/match"),
        ("post", "/internal/invoices/1/refund"),
        ("get", "/internal/exports/invoices.csv?month=2026-12"),
        ("get", "/internal/reports/weekly"),
    ],
)
def test_the_mcp_key_cannot_do_admin_things(client, mcp, method, path):
    response = getattr(client, method)(path, headers=mcp, **({"json": {"invoice_id": 1}} if "match" in path else {}))
    assert response.status_code == 403
    assert "admin" in response.json()["detail"]


def test_the_internal_key_is_still_admin(client, internal_headers):
    assert client.get("/internal/reports/weekly", headers=internal_headers).status_code == 200


def test_an_unknown_key_is_refused(client, mcp):
    assert client.get("/internal/accounts/lapsed", headers={"x-internal-key": "something-else-entirely"}).status_code == 403


def test_without_a_configured_mcp_key_it_is_just_another_wrong_key(client, monkeypatch):
    monkeypatch.setattr("app.deps.MCP_API_KEY", "")
    assert client.get("/internal/accounts/lapsed", headers={"x-internal-key": ""}).status_code == 403
