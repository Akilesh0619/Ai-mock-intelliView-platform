from flask import Blueprint, abort, redirect, render_template, url_for
from extensions import db
from models import Interview, ResumeAnalysis
from routes.profile import ALLOWED_EXPERIENCE_LEVELS
from services.security import (
    ALLOWED_CATEGORIES,
    ALLOWED_DIFFICULTIES,
    ALLOWED_MODES,
    ALLOWED_QUESTION_COUNTS,
    ALLOWED_ROLES,
    get_current_user,
    login_required,
)

pages_bp = Blueprint("pages", __name__)


def _owned_interview_or_403(interview_id: int, user_id: int) -> Interview:
    interview = db.session.get(Interview, interview_id)
    if not interview:
        abort(404)
    if interview.user_id != user_id:
        abort(403)
    return interview


@pages_bp.route("/")
def landing_page():
    return render_template("index.html", roles=ALLOWED_ROLES)


@pages_bp.route("/register")
def register_page():
    if get_current_user():
        return redirect(url_for("pages.dashboard_page"))
    return render_template("register.html")


@pages_bp.route("/login")
def login_page():
    if get_current_user():
        return redirect(url_for("pages.dashboard_page"))
    return render_template("login.html")


@pages_bp.route("/forgot-password")
def forgot_password_page():
    return render_template("forgot_password.html")


@pages_bp.route("/dashboard")
@login_required
def dashboard_page():
    return render_template("dashboard.html")


@pages_bp.route("/interview/setup")
@login_required
def interview_setup_page():
    user = get_current_user()
    resumes = (
        ResumeAnalysis.query.filter_by(user_id=user.id)
        .order_by(ResumeAnalysis.created_at.desc())
        .all()
    )
    return render_template(
        "interview_setup.html",
        roles=ALLOWED_ROLES,
        categories=ALLOWED_CATEGORIES,
        difficulties=ALLOWED_DIFFICULTIES,
        modes=ALLOWED_MODES,
        question_counts=ALLOWED_QUESTION_COUNTS,
        resumes=[r.to_dict() for r in resumes],
        user_settings=user.get_settings(),
    )


@pages_bp.route("/interview/<int:interview_id>/text")
@login_required
def text_interview_page(interview_id: int):
    user = get_current_user()
    interview = _owned_interview_or_403(interview_id, user.id)
    return render_template(
        "text_interview.html",
        interview=interview.to_dict(),
        user_settings=user.get_settings(),
    )


@pages_bp.route("/interview/<int:interview_id>/voice")
@login_required
def voice_interview_page(interview_id: int):
    user = get_current_user()
    interview = _owned_interview_or_403(interview_id, user.id)
    return render_template(
        "voice_interview.html",
        interview=interview.to_dict(),
        user_settings=user.get_settings(),
    )


@pages_bp.route("/resume")
@login_required
def resume_upload_page():
    return render_template("resume.html", roles=ALLOWED_ROLES)


@pages_bp.route("/resume/<int:resume_id>/analysis")
@login_required
def resume_analysis_page(resume_id: int):
    user = get_current_user()
    record = db.session.get(ResumeAnalysis, resume_id)
    if not record:
        abort(404)
    if record.user_id != user.id:
        abort(403)
    return render_template("resume_analysis.html", resume=record.to_dict(include_text=True))


@pages_bp.route("/interview/<int:interview_id>/evaluation")
@login_required
def evaluation_page(interview_id: int):
    user = get_current_user()
    interview = _owned_interview_or_403(interview_id, user.id)
    if interview.report is not None:
        return redirect(url_for("pages.report_page", interview_id=interview.id))
    return render_template("evaluation.html", interview=interview.to_dict())


@pages_bp.route("/report/<int:interview_id>")
@login_required
def report_page(interview_id: int):
    user = get_current_user()
    interview = _owned_interview_or_403(interview_id, user.id)
    return render_template("report.html", interview=interview.to_dict())


@pages_bp.route("/history")
@login_required
def history_page():
    return render_template(
        "history.html",
        roles=ALLOWED_ROLES,
        categories=ALLOWED_CATEGORIES,
    )


@pages_bp.route("/profile")
@login_required
def profile_page():
    return render_template(
        "profile.html",
        roles=ALLOWED_ROLES,
        experience_levels=ALLOWED_EXPERIENCE_LEVELS,
    )


@pages_bp.route("/settings")
@login_required
def settings_page():
    return render_template(
        "settings.html",
        difficulties=ALLOWED_DIFFICULTIES,
        question_counts=ALLOWED_QUESTION_COUNTS,
    )
