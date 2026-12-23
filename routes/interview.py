import json
from flask import Blueprint, jsonify, request
from extensions import db
from models import Answer, Interview, PerformanceReport, Question, ResumeAnalysis
from services.evaluation_service import evaluate_interview_answers
from services.gemini_service import GeminiError
from services.question_service import generate_interview_questions
from services.security import (
    ALLOWED_CATEGORIES,
    ALLOWED_DIFFICULTIES,
    ALLOWED_MODES,
    ALLOWED_QUESTION_COUNTS,
    ALLOWED_ROLES,
    api_login_required,
    get_current_user,
    rate_limit_ai,
)

interview_bp = Blueprint("interview", __name__, url_prefix="/api/interview")


def _get_owned_interview(interview_id: int, user_id: int):
    interview = db.session.get(Interview, interview_id)
    if not interview:
        return None, (jsonify({"error": "Interview not found."}), 404)
    if interview.user_id != user_id:
        return None, (jsonify({"error": "You are not authorized to access this interview."}), 403)
    return interview, None


@interview_bp.route("/create", methods=["POST"])
@api_login_required
def create_interview():
    user = get_current_user()
    data = request.get_json(silent=True) or {}

    job_role = str(data.get("job_role") or "").strip()
    interview_type = str(data.get("interview_type") or "").strip()
    difficulty = str(data.get("difficulty") or "").strip()
    interview_mode = str(data.get("interview_mode") or "").strip()
    resume_id = data.get("resume_id")

    try:
        total_questions = int(data.get("total_questions", 5))
    except (ValueError, TypeError):
        return jsonify({"error": "Number of questions must be 5, 10, or 15."}), 400

    if job_role not in ALLOWED_ROLES:
        return jsonify({"error": "Invalid job role selected."}), 400
    if interview_type not in ALLOWED_CATEGORIES:
        return jsonify({"error": "Invalid interview category selected."}), 400
    if difficulty not in ALLOWED_DIFFICULTIES:
        return jsonify({"error": "Invalid difficulty level selected."}), 400
    if interview_mode not in ALLOWED_MODES:
        return jsonify({"error": "Invalid interview mode selected."}), 400
    if total_questions not in ALLOWED_QUESTION_COUNTS:
        return jsonify({"error": "Number of questions must be 5, 10, or 15."}), 400

    linked_resume = None
    if resume_id not in (None, "", 0, "0"):
        try:
            rid = int(resume_id)
        except (ValueError, TypeError):
            return jsonify({"error": "Invalid resume identifier."}), 400
        linked_resume = db.session.get(ResumeAnalysis, rid)
        if not linked_resume or linked_resume.user_id != user.id:
            return jsonify({"error": "Selected resume was not found or is not accessible."}), 403

    interview = Interview(
        user_id=user.id,
        resume_id=linked_resume.id if linked_resume else None,
        job_role=job_role,
        interview_type=interview_type,
        difficulty=difficulty,
        interview_mode=interview_mode,
        total_questions=total_questions,
        status="created",
    )
    try:
        db.session.add(interview)
        db.session.commit()
    except Exception:
        db.session.rollback()
        return jsonify({"error": "Failed to create interview session."}), 500

    mode_slug = "voice" if interview_mode == "Voice-Based Interview" else "text"
    return (
        jsonify(
            {
                "message": "Interview session created.",
                "interview": interview.to_dict(),
                "redirect_url": f"/interview/{interview.id}/{mode_slug}",
            }
        ),
        201,
    )


@interview_bp.route("/<int:interview_id>/generate-questions", methods=["POST"])
@api_login_required
@rate_limit_ai
def generate_questions_route(interview_id: int):
    user = get_current_user()
    interview, err = _get_owned_interview(interview_id, user.id)
    if err:
        return err

    data = request.get_json(silent=True) or {}
    retry = bool(data.get("retry", False))
    force_fallback = bool(data.get("force_fallback", False))

    existing_questions = interview.questions.order_by(Question.question_order.asc()).all()
    has_answers = interview.answers.count() > 0

    if existing_questions and not retry:
        return (
            jsonify(
                {
                    "interview": interview.to_dict(),
                    "questions": [q.to_dict() for q in existing_questions],
                    "source": interview.question_source,
                    "warning": None,
                }
            ),
            200,
        )

    if has_answers and retry:
        return jsonify({"error": "Cannot regenerate questions after answers have already been submitted."}), 400

    resume_summary = ""
    resume_skills = []
    if interview.resume:
        resume_summary = interview.resume.resume_summary or ""
        resume_skills = interview.resume.get_skills()

    generated, source, warning = generate_interview_questions(
        job_role=interview.job_role,
        interview_type=interview.interview_type,
        difficulty=interview.difficulty,
        total_questions=interview.total_questions,
        experience_level=user.experience_level,
        resume_summary=resume_summary,
        resume_skills=resume_skills,
        force_fallback=force_fallback,
    )

    try:
        if existing_questions:
            Question.query.filter_by(interview_id=interview.id).delete()

        saved_questions = []
        for q_data in generated:
            q = Question(
                interview_id=interview.id,
                question_text=q_data["question_text"],
                question_type=q_data["question_type"],
                question_order=q_data["question_order"],
                topic_tag=q_data["topic_tag"],
            )
            db.session.add(q)
            saved_questions.append(q)

        interview.question_source = source
        if interview.status == "created":
            interview.status = "in_progress"
        db.session.commit()
    except Exception:
        db.session.rollback()
        return jsonify({"error": "Failed to save generated questions."}), 500

    return (
        jsonify(
            {
                "interview": interview.to_dict(),
                "questions": [q.to_dict() for q in saved_questions],
                "source": source,
                "warning": warning,
            }
        ),
        200,
    )


@interview_bp.route("/<int:interview_id>", methods=["GET"])
@api_login_required
def get_interview_detail(interview_id: int):
    user = get_current_user()
    interview, err = _get_owned_interview(interview_id, user.id)
    if err:
        return err

    questions = interview.questions.order_by(Question.question_order.asc()).all()
    answers = interview.answers.all()
    answers_by_qid = {a.question_id: a.to_dict() for a in answers}

    return (
        jsonify(
            {
                "interview": interview.to_dict(),
                "questions": [q.to_dict() for q in questions],
                "answers": answers_by_qid,
                "answered_count": len(answers_by_qid),
                "has_report": interview.report is not None,
            }
        ),
        200,
    )


@interview_bp.route("/<int:interview_id>/submit-answer", methods=["POST"])
@api_login_required
def submit_answer(interview_id: int):
    user = get_current_user()
    interview, err = _get_owned_interview(interview_id, user.id)
    if err:
        return err

    if interview.status == "evaluated":
        return jsonify({"error": "This interview has already been evaluated."}), 400

    data = request.get_json(silent=True) or {}
    try:
        question_id = int(data.get("question_id"))
    except (ValueError, TypeError):
        return jsonify({"error": "Valid question_id is required."}), 400

    user_answer = str(data.get("user_answer") or "").strip()
    if len(user_answer) < 3:
        return jsonify({"error": "Please provide a meaningful answer before submitting."}), 400
    if len(user_answer) > 15000:
        return jsonify({"error": "Answer exceeds maximum length of 15,000 characters."}), 400

    question = Question.query.filter_by(id=question_id, interview_id=interview.id).first()
    if not question:
        return jsonify({"error": "Question not found for this interview."}), 404

    existing_answer = Answer.query.filter_by(interview_id=interview.id, question_id=question.id).first()
    if existing_answer:
        return jsonify({"error": "An answer has already been submitted for this question."}), 409

    answer = Answer(
        interview_id=interview.id,
        question_id=question.id,
        user_answer=user_answer,
    )

    try:
        db.session.add(answer)
        db.session.flush()

        total_q = interview.questions.count()
        answered_count = interview.answers.count()
        if total_q > 0 and answered_count >= total_q:
            interview.status = "completed"
        elif interview.status == "created":
            interview.status = "in_progress"

        db.session.commit()
    except Exception:
        db.session.rollback()
        return jsonify({"error": "Failed to save your answer. Please try again."}), 500

    return (
        jsonify(
            {
                "message": "Answer saved successfully.",
                "answer": answer.to_dict(),
                "answered_count": answered_count,
                "total_questions": total_q,
                "interview_completed": interview.status == "completed",
            }
        ),
        201,
    )


@interview_bp.route("/<int:interview_id>/exit", methods=["POST"])
@api_login_required
def exit_interview(interview_id: int):
    user = get_current_user()
    interview, err = _get_owned_interview(interview_id, user.id)
    if err:
        return err

    if interview.status not in ("completed", "evaluated"):
        interview.status = "exited"
        try:
            db.session.commit()
        except Exception:
            db.session.rollback()
            return jsonify({"error": "Could not update interview status."}), 500

    return jsonify({"message": "Interview progress saved.", "interview": interview.to_dict()}), 200


@interview_bp.route("/<int:interview_id>/evaluate", methods=["POST"])
@api_login_required
@rate_limit_ai
def evaluate_interview_route(interview_id: int):
    user = get_current_user()
    interview, err = _get_owned_interview(interview_id, user.id)
    if err:
        return err

    if interview.report is not None:
        return (
            jsonify(
                {
                    "message": "Evaluation already completed.",
                    "report": interview.report.to_dict(),
                    "redirect_url": f"/report/{interview.id}",
                }
            ),
            200,
        )

    questions = interview.questions.order_by(Question.question_order.asc()).all()
    answers = interview.answers.all()
    answers_by_qid = {a.question_id: a for a in answers}

    qa_pairs = []
    for q in questions:
        ans = answers_by_qid.get(q.id)
        if ans:
            qa_pairs.append(
                {
                    "question_id": q.id,
                    "question_text": q.question_text,
                    "topic_tag": q.topic_tag or q.question_type,
                    "user_answer": ans.user_answer,
                }
            )

    if not qa_pairs:
        return jsonify({"error": "No submitted answers found to evaluate."}), 400

    try:
        eval_result = evaluate_interview_answers(
            job_role=interview.job_role,
            interview_type=interview.interview_type,
            difficulty=interview.difficulty,
            qa_pairs=qa_pairs,
        )
    except GeminiError as exc:
        return (
            jsonify(
                {
                    "error": exc.message,
                    "code": exc.code,
                    "retryable": True,
                }
            ),
            exc.status_code,
        )

    try:
        for ev in eval_result["evaluations"]:
            ans = answers_by_qid.get(ev["question_id"])
            if ans:
                ans.evaluation_score = ev["overall_score"]
                ans.feedback = json.dumps(ev)

        recommendations_payload = {
            "topics_to_study": eval_result["topics_to_study"],
            "skill_gap_analysis": eval_result["skill_gap_analysis"],
            "summary_feedback": eval_result["summary_feedback"],
        }

        report = PerformanceReport(
            user_id=user.id,
            interview_id=interview.id,
            overall_score=eval_result["overall_score"],
            dimension_scores=json.dumps(eval_result["dimension_scores"]),
            strengths=json.dumps(eval_result["overall_strengths"]),
            weaknesses=json.dumps(eval_result["overall_weaknesses"]),
            recommendations=json.dumps(recommendations_payload),
        )
        db.session.add(report)

        interview.overall_score = eval_result["overall_score"]
        interview.status = "evaluated"
        db.session.commit()
    except Exception:
        db.session.rollback()
        return jsonify({"error": "Failed to save AI evaluation results."}), 500

    return (
        jsonify(
            {
                "message": "AI evaluation complete.",
                "report": report.to_dict(),
                "redirect_url": f"/report/{interview.id}",
            }
        ),
        200,
    )


@interview_bp.route("/history", methods=["GET"])
@api_login_required
def get_interview_history():
    user = get_current_user()
    role_filter = (request.args.get("role") or "").strip()
    category_filter = (request.args.get("category") or "").strip()
    status_filter = (request.args.get("status") or "").strip()

    query = Interview.query.filter_by(user_id=user.id)
    if role_filter:
        query = query.filter_by(job_role=role_filter)
    if category_filter:
        query = query.filter_by(interview_type=category_filter)
    if status_filter:
        query = query.filter_by(status=status_filter)

    interviews = query.order_by(Interview.created_at.desc()).all()
    results = []
    for iv in interviews:
        item = iv.to_dict()
        item["answered_count"] = iv.answers.count()
        item["has_report"] = iv.report is not None
        results.append(item)

    return jsonify({"interviews": results}), 200


@interview_bp.route("/report/<int:interview_id>", methods=["GET"])
@api_login_required
def get_interview_report(interview_id: int):
    user = get_current_user()
    interview, err = _get_owned_interview(interview_id, user.id)
    if err:
        return err

    if not interview.report:
        return jsonify({"error": "Performance report has not been generated yet for this interview."}), 404

    questions = interview.questions.order_by(Question.question_order.asc()).all()
    answers_by_qid = {a.question_id: a for a in interview.answers.all()}

    question_evaluations = []
    for q in questions:
        ans = answers_by_qid.get(q.id)
        question_evaluations.append(
            {
                "question": q.to_dict(),
                "answer": ans.to_dict() if ans else None,
            }
        )

    return (
        jsonify(
            {
                "interview": interview.to_dict(),
                "report": interview.report.to_dict(),
                "question_evaluations": question_evaluations,
            }
        ),
        200,
    )
