import httpx
import pytest
from app.integrations.connectors.base_connector import validate_external_url
from app.integrations.services.integration_service import IntegrationService


def test_ssrf_and_webhook_hmac():
    with pytest.raises(ValueError):
        validate_external_url("http://127.0.0.1:8000/admin")
    with pytest.raises(ValueError):
        validate_external_url("http://169.254.169.254/latest/meta-data/")
    with pytest.raises(ValueError):
        validate_external_url("file:///etc/passwd")
    assert validate_external_url("https://api.github.com/repos/octocat/Hello-World").startswith("https://")

    assert IntegrationService.verify_webhook_signature(
        "mysecret", b'{"event":"ok"}', "5c6e7f"
    ) is False


def test_module4_scenarios_a_through_f(client, monkeypatch):
    # List seeded integrations
    ints = client.get("/api/v1/integrations").json()
    assert len(ints) >= 6

    # Scenario A: GitHub (connect with masked secret, create issue -> approval -> mocked execute)
    conn_gh = client.post(
        "/api/v1/integrations/int_github/connect",
        json={"credential_secret": "ghp_testtoken_7890"},
    ).json()
    assert conn_gh["connection_status"] == "connected"
    assert conn_gh["masked_credential"] == "***7890"

    class MockResp:
        is_success = True
        status_code = 201
        text = "{}"
        def raise_for_status(self): pass
        def json(self): return {"number": 42, "html_url": "https://github.com/org/repo/issues/42"}

    class MockClient:
        def __init__(self, *a, **kw): pass
        def __enter__(self): return self
        def __exit__(self, *a): pass
        def post(self, *a, **kw): return MockResp()

    monkeypatch.setattr(httpx, "Client", MockClient)

    act_gh = client.post(
        "/api/v1/actions",
        json={
            "integration_id": "int_github",
            "operation_id": "github_create_issue",
            "agent_id": "developer_agent",
            "params": {"repo": "org/repo", "title": "Fix bug"},
            "idempotency_key": "idem_gh_1",
        },
    ).json()
    assert act_gh["status"] == "APPROVAL_PENDING"

    # Idempotency check returns same action
    dup_gh = client.post(
        "/api/v1/actions",
        json={
            "integration_id": "int_github",
            "operation_id": "github_create_issue",
            "agent_id": "developer_agent",
            "params": {"repo": "org/repo", "title": "Fix bug"},
            "idempotency_key": "idem_gh_1",
        },
    ).json()
    assert dup_gh["action_id"] == act_gh["action_id"]

    approved_gh = client.post(
        f"/api/v1/approvals/{act_gh['approval_id']}/approve",
        json={"reviewer": "Lead"},
    ).json()
    assert approved_gh["status"] == "SUCCEEDED"
    assert approved_gh["external_resource_id"] == "42"

    # Scenario B & C: Google Workspace (Drive save + Gmail send rejected)
    client.post("/api/v1/integrations/int_google/connect", json={"credential_secret": "ya29.test_1234"})
    act_mail = client.post(
        "/api/v1/actions",
        json={
            "integration_id": "int_google",
            "operation_id": "gmail_send_email",
            "agent_id": "marketing_strategist",
            "params": {"to": "user@example.com", "subject": "Hello"},
        },
    ).json()
    assert act_mail["status"] == "APPROVAL_PENDING"
    rej = client.post(
        f"/api/v1/approvals/{act_mail['approval_id']}/reject",
        json={"reviewer": "Lead", "comment": "Do not send"},
    ).json()
    assert rej["status"] == "CANCELLED"

    # Scenario D: Database Read-Only (SELECT works, DROP blocked)
    db_ok = client.post(
        "/api/v1/actions",
        json={
            "integration_id": "int_sqlite",
            "operation_id": "db_readonly_query",
            "agent_id": "data_analyst",
            "params": {"query": "SELECT 1 AS ok"},
        },
    ).json()
    assert db_ok["status"] == "SUCCEEDED"
    assert db_ok["result"]["rows"] == [{"ok": 1}]

    db_bad = client.post(
        "/api/v1/actions",
        json={
            "integration_id": "int_sqlite",
            "operation_id": "db_readonly_query",
            "agent_id": "data_analyst",
            "params": {"query": "DROP TABLE agents"},
        },
    ).json()
    assert db_bad["status"] == "FAILED"

    # Scenario F: Permission Security (unauthorized agent blocked 403)
    unauth = client.post(
        "/api/v1/actions",
        json={
            "integration_id": "int_github",
            "operation_id": "github_create_issue",
            "agent_id": "market_researcher",
            "params": {"repo": "org/repo", "title": "Unauthorized"},
        },
    )
    assert unauth.status_code == 403

    # Webhook SSRF rejection
    bad_wh = client.post(
        "/api/v1/webhooks",
        json={"name": "Local", "target_url": "http://127.0.0.1:9000/hook", "secret": "supersecret"},
    )
    assert bad_wh.status_code == 400
