import os
from pathlib import Path
from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request
from werkzeug.exceptions import RequestEntityTooLarge

load_dotenv(Path(__file__).resolve().parent / ".env")

from config import config_map
from extensions import db
from routes.auth import auth_bp
from routes.dashboard import dashboard_bp
from routes.interview import interview_bp
from routes.pages import pages_bp
from routes.profile import profile_bp
from routes.resume import resume_bp
from services.security import generate_csrf_token, get_current_user, verify_csrf_token


def create_app(config_name: str | None = None) -> Flask:
    load_dotenv(Path(__file__).resolve().parent / ".env")
    app = Flask(__name__)
    env_name = config_name or os.getenv("FLASK_ENV", "development")
    app.config.from_object(config_map.get(env_name, config_map["development"]))
    if not app.config.get("TESTING"):
        app.config["GEMINI_API_KEY"] = os.getenv("GEMINI_API_KEY", "").strip()
        app.config["GEMINI_MODEL"] = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip()
        app.config["GEMINI_FALLBACK_MODELS"] = os.getenv(
            "GEMINI_FALLBACK_MODELS",
            "gemini-3.1-flash-lite,gemini-3-flash-preview,gemini-flash-lite-latest,gemini-3.5-flash-lite",
        ).strip()

    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)
    db.init_app(app)

    app.register_blueprint(pages_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(interview_bp)
    app.register_blueprint(resume_bp)
    app.register_blueprint(profile_bp)

    @app.context_processor
    def inject_globals():
        user = get_current_user()
        return {
            "current_user": user,
            "csrf_token": generate_csrf_token(),
            "active_theme": user.get_settings().get("theme", "light") if user else "light",
        }

    @app.before_request
    def enforce_csrf():
        if request.method in ("POST", "PUT", "PATCH", "DELETE"):
            if not verify_csrf_token():
                return jsonify({"error": "Invalid or missing CSRF token. Please refresh the page."}), 403

    @app.errorhandler(RequestEntityTooLarge)
    def handle_file_too_large(_err):
        return jsonify({"error": "Uploaded file exceeds the 5 MB limit."}), 413

    @app.errorhandler(403)
    def handle_forbidden(_err):
        if request.path.startswith("/api/"):
            return jsonify({"error": "Forbidden."}), 403
        return render_template("error.html", code=403, title="Access Denied", message="You do not have permission to view this resource."), 403

    @app.errorhandler(404)
    def handle_not_found(_err):
        if request.path.startswith("/api/"):
            return jsonify({"error": "Resource not found."}), 404
        return render_template("error.html", code=404, title="Page Not Found", message="The requested page or record could not be found."), 404

    with app.app_context():
        db.create_all()

    return app


if __name__ == "__main__":
    app = create_app()
    app.run(host="127.0.0.1", port=int(os.getenv("PORT", "5000")), debug=app.config.get("DEBUG", False))
