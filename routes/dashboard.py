from flask import Blueprint, jsonify
from models import Interview, PerformanceReport, ResumeAnalysis
from services.security import api_login_required, get_current_user

dashboard_bp = Blueprint("dashboard", __name__, url_prefix="/api")


@dashboard_bp.route("/dashboard", methods=["GET"])
@api_login_required
def get_dashboard():
    user = get_current_user()
    interviews = (
        Interview.query.filter_by(user_id=user.id)
        .order_by(Interview.created_at.desc())
        .all()
    )
    evaluated_reports = (
        PerformanceReport.query.filter_by(user_id=user.id)
        .order_by(PerformanceReport.created_at.asc())
        .all()
    )
    latest_resume = (
        ResumeAnalysis.query.filter_by(user_id=user.id)
        .order_by(ResumeAnalysis.created_at.desc())
        .first()
    )

    scores = [r.overall_score for r in evaluated_reports if r.overall_score is not None]
    total_interviews = len(interviews)
    completed_count = len(scores)
    average_score = round(sum(scores) / len(scores), 1) if scores else None
    best_score = round(max(scores), 1) if scores else None

    recent_history = []
    for iv in interviews[:6]:
        item = iv.to_dict()
        item["has_report"] = iv.report is not None
        recent_history.append(item)

    score_trend = []
    for rep in evaluated_reports[-10:]:
        iv = rep.interview
        label = (
            f"{iv.job_role.split()[0]} ({rep.created_at.strftime('%b %d')})"
            if iv and rep.created_at
            else f"#{rep.interview_id}"
        )
        score_trend.append(
            {
                "interview_id": rep.interview_id,
                "label": label,
                "score": round(rep.overall_score, 1),
                "dimension_scores": rep.get_dimension_scores(),
            }
        )

    # Evidence-based recommended skills to improve (never fabricated)
    recommended_skills = []
    seen_skills = set()
    for rep in reversed(evaluated_reports[-5:]):
        recs = rep.get_recommendations()
        for gap in recs.get("skill_gap_analysis", []):
            status = gap.get("status")
            skill = str(gap.get("skill") or "").strip()
            if skill and status in ("Needs Improvement", "Average") and skill.lower() not in seen_skills:
                seen_skills.add(skill.lower())
                recommended_skills.append(
                    {
                        "skill": skill,
                        "status": status,
                        "evidence": gap.get("evidence", ""),
                        "source": "Interview Evaluation",
                    }
                )
        for topic in recs.get("topics_to_study", []):
            topic_str = str(topic).strip()
            if topic_str and topic_str.lower() not in seen_skills and len(recommended_skills) < 6:
                seen_skills.add(topic_str.lower())
                recommended_skills.append(
                    {
                        "skill": topic_str,
                        "status": "Recommended Study",
                        "evidence": f"Suggested from {rep.interview.job_role if rep.interview else 'recent'} evaluation.",
                        "source": "Performance Report",
                    }
                )

    if not recommended_skills and latest_resume:
        analysis = latest_resume.get_analysis()
        for missing in analysis.get("missing_or_underrepresented_skills", [])[:5]:
            recommended_skills.append(
                {
                    "skill": missing,
                    "status": "Resume Gap",
                    "evidence": f"Not detected in uploaded resume '{latest_resume.file_name}'.",
                    "source": "Resume Analysis",
                }
            )

    return (
        jsonify(
            {
                "user": user.to_dict(),
                "stats": {
                    "total_interviews": total_interviews,
                    "evaluated_interviews": completed_count,
                    "average_score": average_score,
                    "best_score": best_score,
                },
                "recent_interviews": recent_history,
                "score_trend": score_trend,
                "recommended_skills": recommended_skills[:6],
                "latest_resume": latest_resume.to_dict() if latest_resume else None,
            }
        ),
        200,
    )
