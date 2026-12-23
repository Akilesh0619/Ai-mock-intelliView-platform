import secrets
from datetime import datetime, timedelta, timezone
from flask import Blueprint, current_app, jsonify, request, session
from extensions import db
from models import User
from services.security import (
    generate_csrf_token,
    validate_email,
    validate_password_strength,
)

auth_bp = Blueprint("auth", __name__, url_prefix="/api")


@auth_bp.route("/register", methods=["POST"])
def register():
    data = request.get_json(silent=True) or {}
    full_name = str(data.get("full_name") or "").strip()
    email = str(data.get("email") or "").strip().lower()
    password = str(data.get("password") or "")
    confirm_password = str(data.get("confirm_password") or "")

    if not full_name or len(full_name) < 2 or len(full_name) > 120:
        return jsonify({"error": "Full name must be between 2 and 120 characters."}), 400
    if not validate_email(email):
        return jsonify({"error": "Please enter a valid email address."}), 400

    valid_pw, pw_msg = validate_password_strength(password)
    if not valid_pw:
        return jsonify({"error": pw_msg}), 400
    if password != confirm_password:
        return jsonify({"error": "Password and confirm password do not match."}), 400

    existing = User.query.filter_by(email=email).first()
    if existing:
        return jsonify({"error": "An account with this email already exists."}), 409

    user = User(full_name=full_name, email=email)
    user.set_password(password)
    try:
        db.session.add(user)
        db.session.commit()
    except Exception:
        db.session.rollback()
        return jsonify({"error": "Could not create account. Please try again."}), 500

    session.clear()
    session.permanent = True
    session["user_id"] = user.id
    generate_csrf_token()

    return jsonify({"message": "Registration successful.", "user": user.to_dict()}), 201


@auth_bp.route("/login", methods=["POST"])
def login():
    data = request.get_json(silent=True) or {}
    email = str(data.get("email") or "").strip().lower()
    password = str(data.get("password") or "")

    if not validate_email(email) or not password:
        return jsonify({"error": "Email and password are required."}), 400

    user = User.query.filter_by(email=email).first()
    if not user or not user.check_password(password):
        return jsonify({"error": "Invalid email or password."}), 401

    session.clear()
    session.permanent = True
    session["user_id"] = user.id
    generate_csrf_token()

    return jsonify({"message": "Login successful.", "user": user.to_dict()}), 200


@auth_bp.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return jsonify({"message": "Logged out successfully."}), 200


@auth_bp.route("/forgot-password", methods=["POST"])
def forgot_password():
    data = request.get_json(silent=True) or {}
    email = str(data.get("email") or "").strip().lower()

    if not validate_email(email):
        return jsonify({"error": "Please enter a valid email address."}), 400

    user = User.query.filter_by(email=email).first()
    response_payload = {
        "message": "If an account exists for that email, a password reset token has been generated."
    }

    if user:
        token = secrets.token_urlsafe(24)
        user.reset_token = token
        user.reset_token_expires = datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(minutes=30)
        try:
            db.session.commit()
        except Exception:
            db.session.rollback()
            return jsonify({"error": "Failed to generate reset token."}), 500

        # In development/testing (without external SMTP), return token so reset flow can be completed locally
        if current_app.debug or current_app.testing:
            response_payload["reset_token"] = token
            response_payload["expires_in_minutes"] = 30

    return jsonify(response_payload), 200


@auth_bp.route("/reset-password", methods=["POST"])
def reset_password():
    data = request.get_json(silent=True) or {}
    token = str(data.get("token") or "").strip()
    password = str(data.get("password") or "")
    confirm_password = str(data.get("confirm_password") or "")

    if not token:
        return jsonify({"error": "Reset token is required."}), 400
    valid_pw, pw_msg = validate_password_strength(password)
    if not valid_pw:
        return jsonify({"error": pw_msg}), 400
    if password != confirm_password:
        return jsonify({"error": "Password and confirm password do not match."}), 400

    user = User.query.filter_by(reset_token=token).first()
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    if not user or not user.reset_token_expires or user.reset_token_expires < now:
        return jsonify({"error": "Invalid or expired reset token."}), 400

    user.set_password(password)
    user.reset_token = None
    user.reset_token_expires = None
    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        return jsonify({"error": "Could not reset password."}), 500

    return jsonify({"message": "Password reset successful. You can now sign in."}), 200
