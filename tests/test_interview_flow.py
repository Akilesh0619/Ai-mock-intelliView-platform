from services.gemini_service import GeminiError
from tests.conftest import register_user


def test_full_interview_ai_generation_and_evaluation(client, monkeypatch):
    register_user(client, "Frank", "frank@example.com", "Password123")

    def fake_gemini(prompt, system_instruction, temperature=0.35):
        if "Generate exactly" in prompt:
            return {
                "questions": [
                    {"question_text": f"Explain Python concept #{i} in detail.", "question_type": "Technical Interview", "topic_tag": f"Topic {i}"}
                    for i in range(1, 6)
                ]
            }
        # Evaluation prompt
        return {
            "evaluations": [
                {
                    "question_id": qid,
                    "overall_score": 84,
                    "criteria_scores": {
                        "technical_accuracy": 85,
                        "relevance": 90,
                        "completeness": 80,
                        "clarity": 85,
                        "problem_solving": 80,
                    },
                    "strengths": ["Clear explanation of core concepts."],
                    "weaknesses": ["Could include a concrete code example."],
                    "missing_concepts": ["Edge-case handling"],
                    "suggested_improvements": ["Add complexity analysis."],
                    "stronger_answer_example": "A stronger response explicitly compares time complexity.",
                }
                for qid in range(1, 6)
            ],
            "overall_strengths": ["Solid Python fundamentals"],
            "overall_weaknesses": ["Depth on edge cases"],
            "topics_to_study": ["Algorithmic Complexity"],
            "skill_gap_analysis": [
                {"skill": "Python Fundamentals", "status": "Good", "evidence": "Accurately explained core topics in Q1-Q5."},
                {"skill": "Complexity Analysis", "status": "Needs Improvement", "evidence": "Omitted Big-O comparisons in responses."},
            ],
            "summary_feedback": "Strong foundational performance with room to expand on edge cases.",
        }

    monkeypatch.setattr("services.question_service.call_gemini_json", fake_gemini)
    monkeypatch.setattr("services.evaluation_service.call_gemini_json", fake_gemini)

    create_res = client.post(
        "/api/interview/create",
        json={
            "job_role": "Python Developer",
            "interview_type": "Technical Interview",
            "difficulty": "Intermediate",
            "interview_mode": "Text-Based Interview",
            "total_questions": 5,
        },
    )
    assert create_res.status_code == 201
    interview_id = create_res.get_json()["interview"]["id"]

    # Text interview page loads
    assert client.get(f"/interview/{interview_id}/text").status_code == 200

    gen_res = client.post(f"/api/interview/{interview_id}/generate-questions", json={})
    assert gen_res.status_code == 200
    gen_data = gen_res.get_json()
    assert gen_data["source"] == "gemini_ai"
    assert len(gen_data["questions"]) == 5

    # Empty answer rejected
    first_qid = gen_data["questions"][0]["id"]
    empty_res = client.post(
        f"/api/interview/{interview_id}/submit-answer",
        json={"question_id": first_qid, "user_answer": "  "},
    )
    assert empty_res.status_code == 400

    # Submit all 5 answers
    for q in gen_data["questions"]:
        sub = client.post(
            f"/api/interview/{interview_id}/submit-answer",
            json={
                "question_id": q["id"],
                "user_answer": f"Detailed answer covering {q['topic_tag']} with practical examples.",
            },
        )
        assert sub.status_code == 201

    # Duplicate submission prevented
    dup_sub = client.post(
        f"/api/interview/{interview_id}/submit-answer",
        json={"question_id": first_qid, "user_answer": "Duplicate try"},
    )
    assert dup_sub.status_code == 409

    # Evaluate via Gemini
    eval_res = client.post(f"/api/interview/{interview_id}/evaluate", json={})
    assert eval_res.status_code == 200
    eval_data = eval_res.get_json()
    assert eval_data["report"]["overall_score"] == 84.0

    # Report & History & Dashboard reflect real persisted data
    rep_res = client.get(f"/api/interview/report/{interview_id}")
    assert rep_res.status_code == 200
    assert len(rep_res.get_json()["question_evaluations"]) == 5

    hist_res = client.get("/api/interview/history")
    assert hist_res.status_code == 200
    assert len(hist_res.get_json()["interviews"]) == 1
    assert hist_res.get_json()["interviews"][0]["overall_score"] == 84.0

    dash_res = client.get("/api/dashboard").get_json()
    assert dash_res["stats"]["average_score"] == 84.0
    assert dash_res["stats"]["best_score"] == 84.0
    assert len(dash_res["recommended_skills"]) >= 1


def test_question_fallback_and_no_fake_evaluation_on_gemini_failure(client, monkeypatch):
    register_user(client, "Grace", "grace@example.com", "Password123")

    def fail_gemini(*_args, **_kwargs):
        raise GeminiError("missing_api_key", "API key missing", 503)

    monkeypatch.setattr("services.question_service.call_gemini_json", fail_gemini)
    monkeypatch.setattr("services.evaluation_service.call_gemini_json", fail_gemini)

    create_res = client.post(
        "/api/interview/create",
        json={
            "job_role": "Data Analyst",
            "interview_type": "Technical Interview",
            "difficulty": "Beginner",
            "interview_mode": "Voice-Based Interview",
            "total_questions": 5,
        },
    )
    iv_id = create_res.get_json()["interview"]["id"]
    assert client.get(f"/interview/{iv_id}/voice").status_code == 200

    # Question generation gracefully falls back to local bank with friendly warning
    gen_res = client.post(f"/api/interview/{iv_id}/generate-questions", json={})
    assert gen_res.status_code == 200
    assert gen_res.get_json()["source"] == "fallback_question_bank"
    assert gen_res.get_json()["warning"] is not None
    assert len(gen_res.get_json()["questions"]) == 5

    for q in gen_res.get_json()["questions"]:
        client.post(
            f"/api/interview/{iv_id}/submit-answer",
            json={"question_id": q["id"], "user_answer": "SQL joins combine rows across related tables."},
        )

    # Evaluation MUST NOT fake scores when Gemini fails
    eval_res = client.post(f"/api/interview/{iv_id}/evaluate", json={})
    assert eval_res.status_code == 503
    assert eval_res.get_json()["retryable"] is True
