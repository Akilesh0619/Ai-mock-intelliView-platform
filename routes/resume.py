import json
import os
from flask import Blueprint, current_app, jsonify, request
from extensions import db
from models import ResumeAnalysis
from services.resume_service import (
    analyze_resume_text,
    extract_text_from_pdf,
    save_uploaded_pdf,
    validate_pdf_upload,
)
from services.security import ALLOWED_ROLES, api_login_required, get_current_user, rate_limit_ai

resume_bp = Blueprint("resume", __name__, url_prefix="/api/resume")


@resume_bp.route("/upload", methods=["POST"])
@api_login_required
@rate_limit_ai
def upload_resume():
    user = get_current_user()
    file_storage = request.files.get("resume")
    target_role = str(request.form.get("target_role") or user.preferred_role or "Software Engineer").strip()
    if target_role not in ALLOWED_ROLES:
        target_role = "Software Engineer"

    is_valid, err_msg = validate_pdf_upload(file_storage)
    if not is_valid:
        return jsonify({"error": err_msg}), 400

    upload_folder = current_app.config["UPLOAD_FOLDER"]
    original_name, stored_name, full_path = save_uploaded_pdf(file_storage, upload_folder)

    try:
        extracted_text = extract_text_from_pdf(full_path)
    except ValueError as exc:
        if os.path.exists(full_path):
            os.remove(full_path)
        return jsonify({"error": str(exc)}), 400

    skills, summary, analysis = analyze_resume_text(extracted_text, target_role=target_role)
    analysis["target_role"] = target_role

    record = ResumeAnalysis(
        user_id=user.id,
        file_name=original_name,
        stored_filename=stored_name,
        extracted_text=extracted_text,
        extracted_skills=json.dumps(skills),
        resume_summary=summary,
        analysis_result=json.dumps(analysis),
    )

    try:
        db.session.add(record)
        db.session.commit()
    except Exception:
        db.session.rollback()
        if os.path.exists(full_path):
            os.remove(full_path)
        return jsonify({"error": "Failed to save resume analysis."}), 500

    return (
        jsonify(
            {
                "message": "Resume uploaded and analyzed successfully.",
                "resume": record.to_dict(),
                "analysis_url": f"/resume/{record.id}/analysis",
            }
        ),
        201,
    )


@resume_bp.route("/list", methods=["GET"])
@api_login_required
def list_resumes():
    user = get_current_user()
    resumes = (
        ResumeAnalysis.query.filter_by(user_id=user.id)
        .order_by(ResumeAnalysis.created_at.desc())
        .all()
    )
    return jsonify({"resumes": [r.to_dict() for r in resumes]}), 200


@resume_bp.route("/analysis/<int:resume_id>", methods=["GET"])
@api_login_required
def get_resume_analysis(resume_id: int):
    user = get_current_user()
    record = db.session.get(ResumeAnalysis, resume_id)
    if not record:
        return jsonify({"error": "Resume analysis not found."}), 404
    if record.user_id != user.id:
        return jsonify({"error": "You are not authorized to access this resume."}), 403
    return jsonify({"resume": record.to_dict(include_text=True)}), 200


@resume_bp.route("/<int:resume_id>", methods=["DELETE"])
@api_login_required
def delete_resume(resume_id: int):
    user = get_current_user()
    record = db.session.get(ResumeAnalysis, resume_id)
    if not record:
        return jsonify({"error": "Resume not found."}), 404
    if record.user_id != user.id:
        return jsonify({"error": "You are not authorized to delete this resume."}), 403

    full_path = os.path.join(current_app.config["UPLOAD_FOLDER"], record.stored_filename)
    try:
        db.session.delete(record)
        db.session.commit()
        if os.path.exists(full_path):
            os.remove(full_path)
    except Exception:
        db.session.rollback()
        return jsonify({"error": "Failed to delete resume."}), 500

    return jsonify({"message": "Resume deleted successfully."}), 200
