from services.gemini_service import GeminiError, call_gemini_json


def _clamp_score(value) -> float:
    try:
        num = float(value)
    except (ValueError, TypeError):
        return 0.0
    return round(max(0.0, min(100.0, num)), 1)


def _clean_str_list(items, limit: int = 5) -> list[str]:
    if not isinstance(items, list):
        return []
    return [str(x).strip() for x in items if str(x).strip()][:limit]


def _normalize_raw_evaluation(raw, qa_pairs: list[dict]) -> dict:
    if isinstance(raw, list) and len(raw) == len(qa_pairs) and all(
        isinstance(x, dict) and ("overall_score" in x or "criteria_scores" in x) for x in raw
    ):
        raw = {"evaluations": raw}
    if not isinstance(raw, dict) or not isinstance(raw.get("evaluations"), list):
        raise GeminiError("invalid_schema", "Gemini evaluation response is missing 'evaluations'.", 502)
    return raw


def _parse_and_validate_evaluation(raw: dict, qa_pairs: list[dict]) -> dict:
    eval_by_qid = {}
    for ev in raw["evaluations"]:
        if isinstance(ev, dict) and ev.get("question_id") is not None:
            try:
                eval_by_qid[int(ev["question_id"])] = ev
            except (ValueError, TypeError):
                continue

    processed_evals = []
    dim_totals = {
        "technical_accuracy": 0.0,
        "relevance": 0.0,
        "completeness": 0.0,
        "clarity": 0.0,
        "problem_solving": 0.0,
    }

    for idx, item in enumerate(qa_pairs):
        qid = int(item["question_id"])
        ev = eval_by_qid.get(qid)
        if ev is None and idx < len(raw["evaluations"]) and isinstance(raw["evaluations"][idx], dict):
            ev = raw["evaluations"][idx]
        if ev is None:
            raise GeminiError("incomplete_evaluation", f"Gemini omitted evaluation for question {qid}.", 502)

        raw_criteria = ev.get("criteria_scores") or {}
        criteria = {
            "technical_accuracy": _clamp_score(raw_criteria.get("technical_accuracy", ev.get("overall_score", 0))),
            "relevance": _clamp_score(raw_criteria.get("relevance", ev.get("overall_score", 0))),
            "completeness": _clamp_score(raw_criteria.get("completeness", ev.get("overall_score", 0))),
            "clarity": _clamp_score(raw_criteria.get("clarity", ev.get("overall_score", 0))),
            "problem_solving": _clamp_score(raw_criteria.get("problem_solving", ev.get("overall_score", 0))),
        }

        if ev.get("overall_score") is not None:
            q_score = _clamp_score(ev.get("overall_score"))
        else:
            q_score = round(sum(criteria.values()) / 5.0, 1)

        for k, v in criteria.items():
            dim_totals[k] += v

        processed_evals.append(
            {
                "question_id": qid,
                "overall_score": q_score,
                "criteria_scores": criteria,
                "strengths": _clean_str_list(ev.get("strengths"), 4),
                "weaknesses": _clean_str_list(ev.get("weaknesses"), 4),
                "missing_concepts": _clean_str_list(ev.get("missing_concepts"), 5),
                "suggested_improvements": _clean_str_list(ev.get("suggested_improvements"), 4),
                "stronger_answer_example": str(ev.get("stronger_answer_example") or "").strip(),
            }
        )

    count = len(processed_evals)
    dimension_averages = {k: round(v / count, 1) for k, v in dim_totals.items()}
    overall_score = round(sum(e["overall_score"] for e in processed_evals) / count, 1)

    skill_gaps = []
    for entry in raw.get("skill_gap_analysis") or []:
        if not isinstance(entry, dict):
            continue
        skill_name = str(entry.get("skill") or "").strip()
        evidence = str(entry.get("evidence") or "").strip()
        status = str(entry.get("status") or "Average").strip()
        if status not in ("Good", "Average", "Needs Improvement"):
            status = "Average"
        if skill_name and evidence:
            skill_gaps.append({"skill": skill_name, "status": status, "evidence": evidence})

    return {
        "overall_score": overall_score,
        "dimension_scores": dimension_averages,
        "evaluations": processed_evals,
        "overall_strengths": _clean_str_list(raw.get("overall_strengths"), 6),
        "overall_weaknesses": _clean_str_list(raw.get("overall_weaknesses"), 6),
        "topics_to_study": _clean_str_list(raw.get("topics_to_study"), 8),
        "skill_gap_analysis": skill_gaps,
        "summary_feedback": str(raw.get("summary_feedback") or "").strip(),
    }


def evaluate_interview_answers(
    job_role: str,
    interview_type: str,
    difficulty: str,
    qa_pairs: list[dict],
) -> dict:
    """
    Evaluate all question-answer pairs using Google Gemini API.
    Does NOT fake AI evaluation if Gemini fails; raises GeminiError so the caller
    can present a friendly retryable error.
    """
    if not qa_pairs:
        raise ValueError("No answers available to evaluate.")

    system_instruction = (
        "You are a fair, rigorous senior interviewer evaluating mock interview answers for IntelliView AI.\n"
        "Evaluation Rules (MANDATORY):\n"
        "1. Compare each answer directly against the actual question asked.\n"
        "2. Accept technically correct alternative explanations and wording differences when meaning is accurate.\n"
        "3. Do NOT give high scores to irrelevant, off-topic, placeholder, or empty answers.\n"
        "4. Do NOT claim objective certainty or psychometric accuracy beyond what the text answer demonstrates.\n"
        "5. Score each criterion from 0 to 100: technical_accuracy, relevance, completeness, clarity, problem_solving.\n"
        "6. Only include skills in skill_gap_analysis that were directly tested by the questions and answers above; "
        "do NOT recommend or rate skills without supporting evidence from this interview.\n\n"
        "Return strict JSON matching this exact structure:\n"
        "{\n"
        '  "evaluations": [\n'
        "    {\n"
        '      "question_id": 1,\n'
        '      "overall_score": 0,\n'
        '      "criteria_scores": {\n'
        '        "technical_accuracy": 0,\n'
        '        "relevance": 0,\n'
        '        "completeness": 0,\n'
        '        "clarity": 0,\n'
        '        "problem_solving": 0\n'
        "      },\n"
        '      "strengths": ["..."],\n'
        '      "weaknesses": ["..."],\n'
        '      "missing_concepts": ["..."],\n'
        '      "suggested_improvements": ["..."],\n'
        '      "stronger_answer_example": "..."\n'
        "    }\n"
        "  ],\n"
        '  "overall_strengths": ["..."],\n'
        '  "overall_weaknesses": ["..."],\n'
        '  "topics_to_study": ["..."],\n'
        '  "skill_gap_analysis": [\n'
        '    {"skill": "...", "status": "Good | Average | Needs Improvement", "evidence": "..."}\n'
        "  ],\n"
        '  "summary_feedback": "..."\n'
        "}"
    )

    formatted_qa = []
    for idx, item in enumerate(qa_pairs, start=1):
        formatted_qa.append(
            f"Item {idx} (question_id={item['question_id']}, topic={item.get('topic_tag', interview_type)}):\n"
            f"Question: {item['question_text']}\n"
            f"Candidate Answer: {item['user_answer']}\n"
        )

    prompt = (
        f"Role: {job_role}\n"
        f"Interview Category: {interview_type}\n"
        f"Difficulty: {difficulty}\n\n"
        "Evaluate every item below:\n\n"
        + "\n---\n".join(formatted_qa)
    )

    for attempt in range(2):
        try:
            raw = call_gemini_json(prompt=prompt, system_instruction=system_instruction, temperature=0.2)
            normalized = _normalize_raw_evaluation(raw, qa_pairs)
            return _parse_and_validate_evaluation(normalized, qa_pairs)
        except GeminiError as exc:
            if attempt == 0 and exc.code in ("invalid_schema", "incomplete_evaluation"):
                continue
            raise
