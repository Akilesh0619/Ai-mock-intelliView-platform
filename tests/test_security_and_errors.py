import io
from config import build_database_uri
from tests.conftest import login_user, register_user
from tests.test_resume import build_sample_pdf_bytes


def test_cross_user_authorization_isolation(client):
    # User A creates interview and uploads resume
    register_user(client, "User A", "usera@example.com", "Password123")
    iv_res = client.post(
        "/api/interview/create",
        json={
            "job_role": "Backend Developer",
            "interview_type": "Technical Interview",
            "difficulty": "Intermediate",
            "interview_mode": "Text-Based Interview",
            "total_questions": 5,
        },
    )
    iv_id = iv_res.get_json()["interview"]["id"]

    pdf_bytes = build_sample_pdf_bytes(["User A", "Skills", "Python, SQL"])
    res_upload = client.post(
        "/api/resume/upload",
        data={"resume": (io.BytesIO(pdf_bytes), "a.pdf")},
        content_type="multipart/form-data",
    )
    resume_id = res_upload.get_json()["resume"]["id"]

    client.post("/api/logout")

    # User B registers and attempts to access User A's resources
    register_user(client, "User B", "userb@example.com", "Password123")
    assert client.get(f"/api/interview/{iv_id}").status_code == 403
    assert client.get(f"/interview/{iv_id}/text").status_code == 403
    assert client.post(f"/api/interview/{iv_id}/generate-questions", json={}).status_code == 403
    assert client.get(f"/api/interview/report/{iv_id}").status_code == 403
    assert client.get(f"/api/resume/analysis/{resume_id}").status_code == 403
    assert client.delete(f"/api/resume/{resume_id}").status_code == 403
    assert client.get(f"/resume/{resume_id}/analysis").status_code == 403


def test_csrf_protection_enforced_when_enabled(app):
    app.config["WTF_CSRF_ENABLED"] = True
    csrf_client = app.test_client()

    # POST without CSRF token should be rejected with 403
    res = csrf_client.post(
        "/api/register",
        json={
            "full_name": "CSRF Check",
            "email": "csrf@example.com",
            "password": "Password123",
            "confirm_password": "Password123",
        },
    )
    assert res.status_code == 403

    # Fetch CSRF token from HTML page and send in header
    page_html = csrf_client.get("/register").data.decode("utf-8")
    marker = 'name="csrf-token" content="'
    start = page_html.index(marker) + len(marker)
    token = page_html[start : page_html.index('"', start)]

    res_ok = csrf_client.post(
        "/api/register",
        headers={"X-CSRF-Token": token},
        json={
            "full_name": "CSRF Check",
            "email": "csrf@example.com",
            "password": "Password123",
            "confirm_password": "Password123",
        },
    )
    assert res_ok.status_code == 201


def test_mysql_database_uri_builder(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("USE_SQLITE", "false")
    monkeypatch.setenv("MYSQL_HOST", "localhost")
    monkeypatch.setenv("MYSQL_PORT", "3306")
    monkeypatch.setenv("MYSQL_USER", "iv_user")
    monkeypatch.setenv("MYSQL_PASSWORD", "p@ss#word")
    monkeypatch.setenv("MYSQL_DATABASE", "intelliview_ai")

    uri = build_database_uri()
    assert uri.startswith("mysql+pymysql://iv_user:")
    assert "@localhost:3306/intelliview_ai" in uri


def test_rate_limiting_and_history_filters(app, client, monkeypatch):
    from services.gemini_service import GeminiError

    register_user(client, "Rate User", "rate@example.com", "Password123")
    iv_res = client.post(
        "/api/interview/create",
        json={
            "job_role": "Python Developer",
            "interview_type": "Technical Interview",
            "difficulty": "Beginner",
            "interview_mode": "Text-Based Interview",
            "total_questions": 5,
        },
    )
    iv_id = iv_res.get_json()["interview"]["id"]

    # Exit early saves exited status
    exit_res = client.post(f"/api/interview/{iv_id}/exit")
    assert exit_res.status_code == 200
    assert exit_res.get_json()["interview"]["status"] == "exited"

    # History filter works
    hist = client.get("/api/interview/history?role=Python+Developer&status=exited")
    assert hist.status_code == 200
    assert len(hist.get_json()["interviews"]) == 1

    # Rate limit enforcement
    monkeypatch.setattr(
        "services.question_service.call_gemini_json",
        lambda *a, **k: (_ for _ in ()).throw(GeminiError("missing_api_key", "missing", 503)),
    )
    app.config["AI_RATE_LIMIT_REQUESTS"] = 2
    assert client.post(f"/api/interview/{iv_id}/generate-questions", json={"retry": True}).status_code == 200
    assert client.post(f"/api/interview/{iv_id}/generate-questions", json={"retry": True}).status_code == 200
    limited = client.post(f"/api/interview/{iv_id}/generate-questions", json={"retry": True})
    assert limited.status_code == 429
    assert "retry_after" in limited.get_json()
