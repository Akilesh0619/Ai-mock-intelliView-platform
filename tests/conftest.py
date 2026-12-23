import os
import tempfile
import pytest
from app import create_app
from extensions import db
from services.security import clear_rate_limits


@pytest.fixture
def app():
    upload_dir = tempfile.mkdtemp(prefix="iv_uploads_")
    application = create_app("testing")
    application.config["UPLOAD_FOLDER"] = upload_dir
    clear_rate_limits()

    with application.app_context():
        db.create_all()
    yield application
    with application.app_context():
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    return app.test_client()


def register_user(client, full_name="Alice Tester", email="alice@example.com", password="Password123"):
    return client.post(
        "/api/register",
        json={
            "full_name": full_name,
            "email": email,
            "password": password,
            "confirm_password": password,
        },
    )


def login_user(client, email="alice@example.com", password="Password123"):
    return client.post(
        "/api/login",
        json={"email": email, "password": password},
    )
