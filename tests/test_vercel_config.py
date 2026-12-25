import subprocess
import sys
import tempfile
from pathlib import Path
from sqlalchemy import create_engine
from app import create_app
from config import build_database_uri, build_upload_folder


def test_vercel_uses_tmp_sqlite_and_upload_folder_when_no_external_db(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("POSTGRES_URL", raising=False)
    monkeypatch.delenv("USE_SQLITE", raising=False)
    monkeypatch.setenv("VERCEL", "1")
    monkeypatch.setenv("VERCEL_ENV", "production")
    monkeypatch.setenv("MYSQL_HOST", "127.0.0.1")

    uri = build_database_uri()
    upload_dir = build_upload_folder()

    tmp_posix = Path(tempfile.gettempdir()).as_posix()
    assert uri == f"sqlite:///{tmp_posix}/intelliview.db"
    assert Path(upload_dir) == Path(tempfile.gettempdir()) / "intelliview_uploads"


def test_database_url_and_postgres_url_normalize_scheme(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("POSTGRES_URL", "postgres://user:pass@db.example.com:5432/appdb?sslmode=require")
    uri = build_database_uri()
    assert uri == "postgresql://user:pass@db.example.com:5432/appdb?sslmode=require"
    engine = create_engine(uri)
    assert engine.dialect.name == "postgresql"

    monkeypatch.setenv("DATABASE_URL", "postgres://u2:p2@db2.example.com:5432/appdb")
    assert build_database_uri() == "postgresql://u2:p2@db2.example.com:5432/appdb"


def test_vercel_create_app_boots_with_absolute_folders_and_production_mode(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("POSTGRES_URL", raising=False)
    monkeypatch.delenv("USE_SQLITE", raising=False)
    monkeypatch.delenv("FLASK_ENV", raising=False)
    monkeypatch.setenv("VERCEL", "1")
    monkeypatch.setenv("VERCEL_ENV", "preview")

    vercel_app = create_app()
    assert vercel_app.config["DEBUG"] is False
    assert Path(vercel_app.template_folder).is_absolute()
    assert Path(vercel_app.static_folder).is_absolute()
    assert Path(vercel_app.config["UPLOAD_FOLDER"]) == Path(tempfile.gettempdir()) / "intelliview_uploads"

    res = vercel_app.test_client().get("/")
    assert res.status_code == 200


def test_stale_session_user_returns_session_expired_code(client, monkeypatch):
    monkeypatch.setenv("VERCEL", "1")
    with client.session_transaction() as sess:
        sess["user_id"] = 999999

    res = client.post(
        "/api/interview/create",
        json={
            "job_role": "Python Developer",
            "interview_type": "Technical Interview",
            "difficulty": "Intermediate",
            "interview_mode": "Voice-Based Interview",
            "total_questions": 5,
        },
    )
    assert res.status_code == 401
    payload = res.get_json()
    assert payload["code"] == "session_expired"
    assert "DATABASE_URL" in payload["error"]


def test_app_module_exports_wsgi_app_outside_pytest():
    code = (
        "import os; os.environ['VERCEL']='1'; os.environ['VERCEL_ENV']='production'; "
        "import app; from flask import Flask; "
        "assert isinstance(app.app, Flask); "
        "r = app.app.test_client().get('/'); "
        "assert r.status_code == 200, r.status_code; "
        "print('WSGI_EXPORT_OK')"
    )
    proc = subprocess.run([sys.executable, "-B", "-c", code], capture_output=True, text=True, check=True)
    assert "WSGI_EXPORT_OK" in proc.stdout
