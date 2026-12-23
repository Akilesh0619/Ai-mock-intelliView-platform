import httpx
import pytest
from services import evaluation_service, gemini_service
from services.gemini_service import GeminiError


def _make_response(status_code: int, json_body: dict) -> httpx.Response:
    req = httpx.Request("POST", "https://generativelanguage.googleapis.com/v1beta/models/test:generateContent")
    return httpx.Response(status_code=status_code, json=json_body, request=req)


def _ok_json_response(payload_text: str) -> httpx.Response:
    return _make_response(
        200,
        {"candidates": [{"finishReason": "STOP", "content": {"parts": [{"text": payload_text}]}}]},
    )


def _install_fake_client(monkeypatch, handler):
    called_models = []

    class FakeClient:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def post(self, url, params=None, json=None, timeout=None):
            model = url.split("/models/")[1].split(":generateContent")[0]
            called_models.append(model)
            return handler(model, len(called_models))

    monkeypatch.setattr("services.gemini_service.httpx.Client", FakeClient)
    monkeypatch.setattr("services.gemini_service.time.sleep", lambda *_args: None)
    return called_models


def test_gemini_falls_back_to_healthy_model_on_503_high_demand(app, monkeypatch):
    app.config["GEMINI_API_KEY"] = "test-key-123"
    app.config["GEMINI_MODEL"] = "gemini-3.5-flash-lite"
    app.config["GEMINI_FALLBACK_MODELS"] = "gemini-3.1-flash-lite,gemini-3-flash-preview"

    def handler(model, _attempt):
        if model == "gemini-3.5-flash-lite":
            return _make_response(
                503,
                {"error": {"code": 503, "message": "This model is currently experiencing high demand."}},
            )
        return _ok_json_response('{"ok": true, "model": "' + model + '"}')

    called = _install_fake_client(monkeypatch, handler)

    with app.app_context():
        result = gemini_service.call_gemini_json("ping", "Return JSON")

    assert result == {"ok": True, "model": "gemini-3.1-flash-lite"}
    assert called == ["gemini-3.5-flash-lite", "gemini-3.1-flash-lite"]


def test_gemini_skips_404_and_recovers_from_timeout(app, monkeypatch):
    app.config["GEMINI_API_KEY"] = "test-key-123"
    app.config["GEMINI_MODEL"] = "gemini-2.5-flash"
    app.config["GEMINI_FALLBACK_MODELS"] = "gemini-3.5-flash-lite,gemini-3.1-flash-lite"

    def handler(model, _attempt):
        if model == "gemini-2.5-flash":
            return _make_response(404, {"error": {"message": "Model no longer available"}})
        if model == "gemini-3.5-flash-lite":
            raise httpx.ReadTimeout("timed out")
        return _ok_json_response('{"recovered": true}')

    called = _install_fake_client(monkeypatch, handler)

    with app.app_context():
        result = gemini_service.call_gemini_json("ping", "Return JSON")

    assert result == {"recovered": True}
    assert called == ["gemini-2.5-flash", "gemini-3.5-flash-lite", "gemini-3.1-flash-lite"]


def test_gemini_retries_transient_503_before_raising_503(app, monkeypatch):
    app.config["GEMINI_API_KEY"] = "test-key-123"
    app.config["GEMINI_MODEL"] = "gemini-3.5-flash-lite"
    app.config["GEMINI_FALLBACK_MODELS"] = "gemini-3.1-flash-lite"

    def handler(_model, _attempt):
        return _make_response(
            503,
            {"error": {"code": 503, "message": "This model is currently experiencing high demand."}},
        )

    called = _install_fake_client(monkeypatch, handler)

    with app.app_context():
        with pytest.raises(GeminiError) as exc_info:
            gemini_service.call_gemini_json("ping", "Return JSON")

    assert exc_info.value.status_code == 503
    assert exc_info.value.code == "service_unavailable"
    assert called == [
        "gemini-3.5-flash-lite",
        "gemini-3.1-flash-lite",
        "gemini-3.5-flash-lite",
        "gemini-3.1-flash-lite",
    ]


def test_gemini_auth_error_fails_fast_without_fallback(app, monkeypatch):
    app.config["GEMINI_API_KEY"] = "bad-key"
    app.config["GEMINI_MODEL"] = "gemini-3.5-flash-lite"
    app.config["GEMINI_FALLBACK_MODELS"] = "gemini-3.1-flash-lite,gemini-3-flash-preview"

    def handler(_model, _attempt):
        return _make_response(403, {"error": {"message": "API key not valid"}})

    called = _install_fake_client(monkeypatch, handler)

    with app.app_context():
        with pytest.raises(GeminiError) as exc_info:
            gemini_service.call_gemini_json("ping", "Return JSON")

    assert exc_info.value.code == "auth_error"
    assert called == ["gemini-3.5-flash-lite"]


def test_evaluation_retries_once_on_incomplete_schema(monkeypatch):
    attempts = {"count": 0}

    def flaky_eval(prompt, system_instruction, temperature=0.2):
        attempts["count"] += 1
        if attempts["count"] == 1:
            return {"evaluations": []}
        return {
            "evaluations": [
                {
                    "question_id": 10,
                    "overall_score": 88,
                    "criteria_scores": {
                        "technical_accuracy": 90,
                        "relevance": 90,
                        "completeness": 85,
                        "clarity": 88,
                        "problem_solving": 87,
                    },
                    "strengths": ["Clear answer"],
                    "weaknesses": [],
                    "missing_concepts": [],
                    "suggested_improvements": [],
                    "stronger_answer_example": "Good structure.",
                }
            ],
            "overall_strengths": ["Strong HTTP fundamentals"],
            "overall_weaknesses": [],
            "topics_to_study": [],
            "skill_gap_analysis": [{"skill": "HTTP", "status": "Good", "evidence": "Explained request lifecycle."}],
            "summary_feedback": "Solid response.",
        }

    monkeypatch.setattr("services.evaluation_service.call_gemini_json", flaky_eval)

    result = evaluation_service.evaluate_interview_answers(
        job_role="Web Developer",
        interview_type="Technical Interview",
        difficulty="Intermediate",
        qa_pairs=[{"question_id": 10, "question_text": "Explain HTTP.", "topic_tag": "HTTP", "user_answer": "HTTP works over TCP."}],
    )

    assert attempts["count"] == 2
    assert result["overall_score"] == 88.0
