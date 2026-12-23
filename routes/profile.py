from flask import Blueprint, jsonify, request
from extensions import db
from services.security import (
    ALLOWED_DIFFICULTIES,
    ALLOWED_QUESTION_COUNTS,
    ALLOWED_ROLES,
    api_login_required,
    get_current_user,
    validate_password_strength,
)

profile_bp = Blueprint("profile", __name__, url_prefix="/api")

ALLOWED_EXPERIENCE_LEVELS = [
    "Student / Intern",
    "Fresher / Entry-Level",
    "1-3 Years Experience",
    "3-5 Years Experience",
    "5+ Years Experience",
]


@profile_bp.route("/profile", methods=["GET"])
@api_login_required
def get_profile():
    user = get_current_user()
    return jsonify({"user": user.to_dict()}), 200


@profile_bp.route("/profile", methods=["PUT"])
@api_login_required
def update_profile():
    user = get_current_user()
    data = request.get_json(silent=True) or {}

    full_name = str(data.get("full_name") or "").strip()
    experience_level = str(data.get("experience_level") or user.experience_level).strip()
    preferred_role = str(data.get("preferred_role") or user.preferred_role).strip()
    bio = str(data.get("bio") or "").strip()

    if not full_name or len(full_name) < 2 or len(full_name) > 120:
        return jsonify({"error": "Full name must be between 2 and 120 characters."}), 400
    if experience_level not in ALLOWED_EXPERIENCE_LEVELS:
        return jsonify({"error": "Invalid experience level selected."}), 400
    if preferred_role not in ALLOWED_ROLES:
        return jsonify({"error": "Invalid preferred job role selected."}), 400
    if len(bio) > 1000:
        return jsonify({"error": "Bio cannot exceed 1,000 characters."}), 400

    user.full_name = full_name
    user.experience_level = experience_level
    user.preferred_role = preferred_role
    user.bio = bio

    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        return jsonify({"error": "Failed to update profile."}), 500

    return jsonify({"message": "Profile updated successfully.", "user": user.to_dict()}), 200


@profile_bp.route("/settings", methods=["PUT"])
@api_login_required
def update_settings():
    user = get_current_user()
    data = request.get_json(silent=True) or {}

    theme = str(data.get("theme") or "light").strip()
    if theme not in ("light", "dark"):
        return jsonify({"error": "Theme must be light or dark."}), 400

    voice_auto_read = bool(data.get("voice_auto_read", True))
    try:
        voice_rate = float(data.get("voice_rate", 1.0))
        voice_rate = round(max(0.7, min(1.5, voice_rate)), 2)
    except (ValueError, TypeError):
        return jsonify({"error": "Voice speech rate must be a valid number."}), 400

    default_difficulty = str(data.get("default_difficulty") or "Intermediate").strip()
    if default_difficulty not in ALLOWED_DIFFICULTIES:
        return jsonify({"error": "Invalid default difficulty."}), 400

    try:
        default_question_count = int(data.get("default_question_count", 5))
        if default_question_count not in ALLOWED_QUESTION_COUNTS:
            return jsonify({"error": "Default question count must be 5, 10, or 15."}), 400
    except (ValueError, TypeError):
        return jsonify({"error": "Invalid default question count."}), 400

    try:
        timer_seconds = int(data.get("timer_seconds_per_question", 120))
        timer_seconds = max(60, min(600, timer_seconds))
    except (ValueError, TypeError):
        return jsonify({"error": "Timer seconds must be between 60 and 600."}), 400

    user.set_settings(
        {
            "theme": theme,
            "voice_auto_read": voice_auto_read,
            "voice_rate": voice_rate,
            "default_difficulty": default_difficulty,
            "default_question_count": default_question_count,
            "timer_seconds_per_question": timer_seconds,
        }
    )
    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        return jsonify({"error": "Failed to save settings."}), 500

    return jsonify({"message": "Settings saved successfully.", "settings": user.get_settings()}), 200


@profile_bp.route("/change-password", methods=["POST"])
@api_login_required
def change_password():
    user = get_current_user()
    data = request.get_json(silent=True) or {}

    current_password = str(data.get("current_password") or "")
    new_password = str(data.get("new_password") or "")
    confirm_password = str(data.get("confirm_password") or "")

    if not user.check_password(current_password):
        return jsonify({"error": "Current password is incorrect."}), 400

    valid_pw, pw_msg = validate_password_strength(new_password)
    if not valid_pw:
        return jsonify({"error": pw_msg}), 400
    if new_password != confirm_password:
        return jsonify({"error": "New password and confirmation do not match."}), 400

    user.set_password(new_password)
    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        return jsonify({"error": "Failed to update password."}), 500

    return jsonify({"message": "Password changed successfully."}), 200
