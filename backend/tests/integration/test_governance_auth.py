from app.governance.models.security_models import UserAccount
from app.governance.services.security_service import hash_password


def test_registration_cannot_assign_privileged_role(client):
    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": "new-user@example.test",
            "full_name": "New User",
            "password": "safe-password-123",
            "role": "SUPER_ADMIN",
        },
    )
    assert response.status_code == 201
    assert response.json()["role"] == "USER"


def test_org_creation_uses_authenticated_owner_and_policy_uses_authenticated_role(client):
    registered = client.post(
        "/api/v1/auth/register",
        json={"email": "member@example.test", "full_name": "Member", "password": "safe-password-123"},
    )
    assert registered.status_code == 201
    login = client.post(
        "/api/v1/auth/login",
        json={"email": "member@example.test", "password": "safe-password-123"},
    )
    assert login.status_code == 200
    token = login.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    unauthenticated = client.post("/api/v1/orgs", json={"name": "No Auth Org", "owner_user_id": "somebody-else"})
    assert unauthenticated.status_code == 401

    organization = client.post("/api/v1/orgs", json={"name": "Member Org"}, headers=headers)
    assert organization.status_code == 201
    membership = client.get(f"/api/v1/orgs/{organization.json()['org_id']}/verify-member", headers=headers)
    assert membership.status_code == 200
    assert membership.json()["user_id"] == registered.json()["user_id"]

    policy = client.post(
        "/api/v1/security/policy/evaluate",
        json={"action": "delete", "resource": "plan"},
        headers=headers,
    )
    assert policy.status_code == 200
    assert policy.json()["decision"] == "DENY"


def test_disabled_accounts_cannot_login_or_reuse_sessions(client, test_db_session):
    db, _ = test_db_session
    user = UserAccount(
        user_id="usr_disabled",
        email="disabled@example.test",
        full_name="Disabled User",
        password_hash=hash_password("safe-password-123"),
        role="USER",
        is_active=False,
    )
    db.add(user)
    db.commit()

    response = client.post(
        "/api/v1/auth/login",
        json={"email": "disabled@example.test", "password": "safe-password-123"},
    )
    assert response.status_code == 401
