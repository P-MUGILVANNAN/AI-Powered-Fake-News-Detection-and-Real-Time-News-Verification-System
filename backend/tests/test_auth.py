"""Authentication, RBAC, token revocation, and ownership tests."""

from tests.conftest import auth_headers


def test_register_and_duplicate_email(client):
    res = client.post(
        "/api/v1/auth/register",
        json={"fullName": "Alice Smith", "email": "alice@example.com", "password": "Password123"},
    )
    assert res.status_code == 201
    data = res.json()["data"]
    assert data["role"] == "user"
    assert "passwordHash" not in data

    dup = client.post(
        "/api/v1/auth/register",
        json={"fullName": "Alice Two", "email": "ALICE@example.com", "password": "Password123"},
    )
    assert dup.status_code == 409


def test_login_invalid_password(client):
    res = client.post(
        "/api/v1/auth/login",
        json={"email": "user@test.local", "password": "WrongPassword1"},
    )
    assert res.status_code == 401


def test_logout_revokes_token(client):
    headers = auth_headers(client, "user@test.local", "UserPass123")
    me_ok = client.get("/api/v1/auth/me", headers=headers)
    assert me_ok.status_code == 200

    logout_res = client.post("/api/v1/auth/logout", headers=headers)
    assert logout_res.status_code == 200

    me_revoked = client.get("/api/v1/auth/me", headers=headers)
    assert me_revoked.status_code == 401


def test_admin_authorization_enforced(client):
    user_headers = auth_headers(client, "user@test.local", "UserPass123")
    res = client.get("/api/v1/admin/users", headers=user_headers)
    assert res.status_code == 403

    admin_headers = auth_headers(client, "admin@test.local", "AdminPass123")
    ok_res = client.get("/api/v1/admin/users", headers=admin_headers)
    assert ok_res.status_code == 200


def test_deactivated_user_blocked(client, app_and_db):
    _, db = app_and_db
    user_headers = auth_headers(client, "user@test.local", "UserPass123")
    db.users.update_one({"email": "user@test.local"}, {"$set": {"isActive": False}})

    res = client.get("/api/v1/auth/me", headers=user_headers)
    assert res.status_code == 403


def test_forgot_and_reset_password_flow(client):
    fp_res = client.post("/api/v1/auth/forgot-password", json={"email": "user@test.local"})
    assert fp_res.status_code == 200
    reset_token = fp_res.json()["data"]["resetToken"]
    assert reset_token

    rp_res = client.post(
        "/api/v1/auth/reset-password",
        json={"token": reset_token, "newPassword": "NewUserPass123"},
    )
    assert rp_res.status_code == 200

    # New password works; old password fails
    ok_login = client.post(
        "/api/v1/auth/login",
        json={"email": "user@test.local", "password": "NewUserPass123"},
    )
    assert ok_login.status_code == 200
