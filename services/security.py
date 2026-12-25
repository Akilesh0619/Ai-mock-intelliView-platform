import os
import re
import secrets
import time
from collections import defaultdict, deque
from functools import wraps
from threading import Lock
from flask import current_app, g, jsonify, redirect, request, session, url_for
from extensions import db
from models import User

ALLOWED_ROLES = [
    "Python Developer",
    "Java Developer",
    "Web Developer",
    "Frontend Developer",
    "Backend Developer",
    "Data Analyst",
    "Data Scientist",
    "AI/ML Engineer",
    "Software Engineer",
    "Full Stack Developer",
]

ALLOWED_CATEGORIES = [
    "Technical Interview",
    "HR Interview",
    "Behavioral Interview",
    "Coding Interview",
]

ALLOWED_DIFFICULTIES = ["Beginner", "Intermediate", "Advanced"]
ALLOWED_MODES = ["Text-Based Interview", "Voice-Based Interview"]
ALLOWED_QUESTION_COUNTS = [5, 10, 15]

EMAIL_REGEX = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")

_rate_limit_lock = Lock()
_rate_limit_buckets: dict[str, deque[float]] = defaultdict(deque)


def validate_email(email: str) -> bool:
    if not email or len(email) > 190:
        return False
    return bool(EMAIL_REGEX.match(email.strip()))


def validate_password_strength(password: str) -> tuple[bool, str]:
    if not password or len(password) < 8:
        return False, "Password must be at least 8 characters long."
    if len(password) > 128:
        return False, "Password must not exceed 128 characters."
    if not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password):
        return False, "Password must include at least one letter and one number."
    return True, ""


def get_current_user() -> User | None:
    user_id = session.get("user_id")
    if hasattr(g, "_cached_user") and getattr(g, "_cached_user_id", None) == user_id:
        return g._cached_user
    if not user_id:
        g._cached_user = None
        g._cached_user_id = None
        g._session_expired = False
        return None
    user = db.session.get(User, user_id)
    if user is None:
        session.pop("user_id", None)
        g._cached_user_id = None
        g._session_expired = True
    else:
        g._cached_user_id = user.id
        g._session_expired = False
    g._cached_user = user
    return user


def generate_csrf_token() -> str:
    token = session.get("_csrf_token")
    if not token:
        token = secrets.token_urlsafe(32)
        session["_csrf_token"] = token
    return token


def verify_csrf_token() -> bool:
    if not current_app.config.get("WTF_CSRF_ENABLED", True):
        return True
    expected = session.get("_csrf_token")
    if not expected:
        return False
    provided = request.headers.get("X-CSRF-Token")
    if not provided:
        if request.is_json:
            body = request.get_json(silent=True) or {}
            provided = body.get("csrf_token")
        else:
            provided = request.form.get("csrf_token")
    if not provided:
        return False
    return secrets.compare_digest(str(expected), str(provided))


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        user = get_current_user()
        if not user:
            return redirect(url_for("pages.login_page", next=request.path))
        return view(*args, **kwargs)

    return wrapped


def api_login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        user = get_current_user()
        if not user:
            if getattr(g, "_session_expired", False):
                is_ephemeral = bool(os.getenv("VERCEL")) and str(
                    current_app.config.get("SQLALCHEMY_DATABASE_URI", "")
                ).startswith("sqlite:///")
                msg = (
                    "Your temporary preview session expired because the server instance restarted. "
                    "Please sign in again, or configure DATABASE_URL on Vercel for persistent accounts."
                    if is_ephemeral
                    else "Your session expired. Please log in again."
                )
                return jsonify({"error": msg, "code": "session_expired"}), 401
            return jsonify({"error": "Authentication required. Please log in."}), 401
        return view(*args, **kwargs)

    return wrapped


def rate_limit_ai(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        max_requests = int(current_app.config.get("AI_RATE_LIMIT_REQUESTS", 25))
        window_seconds = int(current_app.config.get("AI_RATE_LIMIT_WINDOW_SECONDS", 60))
        user = get_current_user()
        key = f"user:{user.id}" if user else f"ip:{request.remote_addr or 'unknown'}"
        now = time.monotonic()

        with _rate_limit_lock:
            bucket = _rate_limit_buckets[key]
            while bucket and (now - bucket[0]) > window_seconds:
                bucket.popleft()
            if len(bucket) >= max_requests:
                retry_after = max(1, int(window_seconds - (now - bucket[0])))
                return (
                    jsonify(
                        {
                            "error": "Rate limit exceeded for AI requests. Please wait a moment before retrying.",
                            "retry_after": retry_after,
                        }
                    ),
                    429,
                )
            bucket.append(now)

        return view(*args, **kwargs)

    return wrapped


def clear_rate_limits() -> None:
    with _rate_limit_lock:
        _rate_limit_buckets.clear()
