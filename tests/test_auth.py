from models import User
from tests.conftest import login_user, register_user


def test_user_registration_and_password_hashing(client, app):
    res = register_user(client, "Alice Johnson", "alice@example.com", "SecurePass1")
    assert res.status_code == 201
    data = res.get_json()
    assert data["user"]["email"] == "alice@example.com"
    assert "password_hash" not in data["user"]

    with app.app_context():
        user = User.query.filter_by(email="alice@example.com").first()
        assert user is not None
        assert user.password_hash != "SecurePass1"
        assert user.check_password("SecurePass1")


def test_duplicate_email_prevention(client):
    res1 = register_user(client, "Alice", "dup@example.com", "Password123")
    assert res1.status_code == 201

    client.post("/api/logout")
    res2 = register_user(client, "Alice Two", "dup@example.com", "Password123")
    assert res2.status_code == 409
    assert "already exists" in res2.get_json()["error"].lower()


def test_registration_validation_errors(client):
    bad_pw = register_user(client, "Bob", "bob@example.com", "short")
    assert bad_pw.status_code == 400

    mismatch = client.post(
        "/api/register",
        json={
            "full_name": "Bob",
            "email": "bob@example.com",
            "password": "Password123",
            "confirm_password": "Different123",
        },
    )
    assert mismatch.status_code == 400


def test_login_logout_and_protected_routes(client):
    # Unauthenticated dashboard redirect & API 401
    assert client.get("/dashboard").status_code == 302
    assert client.get("/api/dashboard").status_code == 401

    register_user(client, "Charlie", "charlie@example.com", "Password123")
    assert client.get("/dashboard").status_code == 200

    logout_res = client.post("/api/logout")
    assert logout_res.status_code == 200
    assert client.get("/api/dashboard").status_code == 401

    bad_login = login_user(client, "charlie@example.com", "WrongPass1")
    assert bad_login.status_code == 401

    good_login = login_user(client, "charlie@example.com", "Password123")
    assert good_login.status_code == 200
    assert client.get("/api/dashboard").status_code == 200


def test_forgot_and_reset_password_flow(client):
    register_user(client, "Dana", "dana@example.com", "OldPass123")
    client.post("/api/logout")

    forgot_res = client.post("/api/forgot-password", json={"email": "dana@example.com"})
    assert forgot_res.status_code == 200
    token = forgot_res.get_json().get("reset_token")
    assert token

    reset_res = client.post(
        "/api/reset-password",
        json={"token": token, "password": "NewPass456", "confirm_password": "NewPass456"},
    )
    assert reset_res.status_code == 200

    assert login_user(client, "dana@example.com", "OldPass123").status_code == 401
    assert login_user(client, "dana@example.com", "NewPass456").status_code == 200


def test_login_page_includes_show_password_toggle(client):
    res = client.get("/login")
    assert res.status_code == 200
    html = res.data.decode("utf-8")
    assert 'id="loginPassword"' in html
    assert 'id="toggleLoginPassword"' in html
    assert 'aria-label="Show password"' in html

    js_res = client.get("/static/js/auth.js")
    assert js_res.status_code == 200
    assert b"toggleLoginPassword" in js_res.data


def test_register_page_includes_show_password_toggles(client):
    res = client.get("/register")
    assert res.status_code == 200
    html = res.data.decode("utf-8")
    assert 'id="regPassword"' in html
    assert 'id="toggleRegPassword"' in html
    assert 'id="regConfirmPassword"' in html
    assert 'id="toggleRegConfirmPassword"' in html

    js_res = client.get("/static/js/auth.js")
    assert js_res.status_code == 200
    assert b"toggleRegPassword" in js_res.data
    assert b"toggleRegConfirmPassword" in js_res.data
