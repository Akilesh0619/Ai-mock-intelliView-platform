import json
from datetime import datetime, timezone
from werkzeug.security import generate_password_hash, check_password_hash
from extensions import db


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class User(db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(190), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    experience_level = db.Column(db.String(50), nullable=False, default="Fresher / Entry-Level")
    preferred_role = db.Column(db.String(100), nullable=False, default="Python Developer")
    bio = db.Column(db.Text, nullable=True)
    settings_json = db.Column(db.Text, nullable=True)
    reset_token = db.Column(db.String(128), nullable=True, index=True)
    reset_token_expires = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)

    interviews = db.relationship("Interview", backref="user", lazy="dynamic", cascade="all, delete-orphan")
    resumes = db.relationship("ResumeAnalysis", backref="user", lazy="dynamic", cascade="all, delete-orphan")
    reports = db.relationship("PerformanceReport", backref="user", lazy="dynamic", cascade="all, delete-orphan")

    def set_password(self, password: str) -> None:
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)

    def get_settings(self) -> dict:
        defaults = {
            "theme": "light",
            "voice_auto_read": True,
            "voice_rate": 1.0,
            "default_difficulty": "Intermediate",
            "default_question_count": 5,
            "timer_seconds_per_question": 120,
        }
        if not self.settings_json:
            return defaults
        try:
            loaded = json.loads(self.settings_json)
            defaults.update(loaded)
        except (ValueError, TypeError):
            pass
        return defaults

    def set_settings(self, data: dict) -> None:
        current = self.get_settings()
        current.update(data)
        self.settings_json = json.dumps(current)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "full_name": self.full_name,
            "email": self.email,
            "experience_level": self.experience_level,
            "preferred_role": self.preferred_role,
            "bio": self.bio or "",
            "settings": self.get_settings(),
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class ResumeAnalysis(db.Model):
    __tablename__ = "resume_analysis"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    file_name = db.Column(db.String(255), nullable=False)
    stored_filename = db.Column(db.String(255), nullable=False)
    extracted_text = db.Column(db.Text, nullable=True)
    extracted_skills = db.Column(db.Text, nullable=False, default="[]")
    resume_summary = db.Column(db.Text, nullable=False, default="")
    analysis_result = db.Column(db.Text, nullable=False, default="{}")
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)

    def get_skills(self) -> list:
        try:
            return json.loads(self.extracted_skills or "[]")
        except (ValueError, TypeError):
            return []

    def get_analysis(self) -> dict:
        try:
            return json.loads(self.analysis_result or "{}")
        except (ValueError, TypeError):
            return {}

    def to_dict(self, include_text: bool = False) -> dict:
        payload = {
            "id": self.id,
            "user_id": self.user_id,
            "file_name": self.file_name,
            "extracted_skills": self.get_skills(),
            "resume_summary": self.resume_summary,
            "analysis_result": self.get_analysis(),
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
        if include_text:
            payload["extracted_text"] = self.extracted_text or ""
        return payload


class Interview(db.Model):
    __tablename__ = "interviews"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    resume_id = db.Column(db.Integer, db.ForeignKey("resume_analysis.id", ondelete="SET NULL"), nullable=True)
    job_role = db.Column(db.String(100), nullable=False)
    interview_type = db.Column(db.String(80), nullable=False)
    difficulty = db.Column(db.String(50), nullable=False)
    interview_mode = db.Column(db.String(50), nullable=False)
    total_questions = db.Column(db.Integer, nullable=False, default=5)
    overall_score = db.Column(db.Float, nullable=True)
    status = db.Column(db.String(40), nullable=False, default="created", index=True)
    question_source = db.Column(db.String(40), nullable=False, default="pending")
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)

    questions = db.relationship(
        "Question", backref="interview", lazy="dynamic", cascade="all, delete-orphan", order_by="Question.question_order"
    )
    answers = db.relationship("Answer", backref="interview", lazy="dynamic", cascade="all, delete-orphan")
    report = db.relationship("PerformanceReport", backref="interview", uselist=False, cascade="all, delete-orphan")
    resume = db.relationship("ResumeAnalysis", lazy="joined")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "user_id": self.user_id,
            "resume_id": self.resume_id,
            "job_role": self.job_role,
            "interview_type": self.interview_type,
            "difficulty": self.difficulty,
            "interview_mode": self.interview_mode,
            "total_questions": self.total_questions,
            "overall_score": round(self.overall_score, 1) if self.overall_score is not None else None,
            "status": self.status,
            "question_source": self.question_source,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class Question(db.Model):
    __tablename__ = "questions"

    id = db.Column(db.Integer, primary_key=True)
    interview_id = db.Column(db.Integer, db.ForeignKey("interviews.id", ondelete="CASCADE"), nullable=False, index=True)
    question_text = db.Column(db.Text, nullable=False)
    question_type = db.Column(db.String(80), nullable=False)
    question_order = db.Column(db.Integer, nullable=False)
    topic_tag = db.Column(db.String(100), nullable=True)

    answer = db.relationship("Answer", backref="question", uselist=False, cascade="all, delete-orphan")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "interview_id": self.interview_id,
            "question_text": self.question_text,
            "question_type": self.question_type,
            "question_order": self.question_order,
            "topic_tag": self.topic_tag or self.question_type,
        }


class Answer(db.Model):
    __tablename__ = "answers"

    id = db.Column(db.Integer, primary_key=True)
    interview_id = db.Column(db.Integer, db.ForeignKey("interviews.id", ondelete="CASCADE"), nullable=False, index=True)
    question_id = db.Column(db.Integer, db.ForeignKey("questions.id", ondelete="CASCADE"), nullable=False, unique=True, index=True)
    user_answer = db.Column(db.Text, nullable=False)
    evaluation_score = db.Column(db.Float, nullable=True)
    feedback = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)

    def get_feedback(self) -> dict:
        if not self.feedback:
            return {}
        try:
            return json.loads(self.feedback)
        except (ValueError, TypeError):
            return {"summary": self.feedback}

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "interview_id": self.interview_id,
            "question_id": self.question_id,
            "user_answer": self.user_answer,
            "evaluation_score": round(self.evaluation_score, 1) if self.evaluation_score is not None else None,
            "feedback": self.get_feedback(),
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class PerformanceReport(db.Model):
    __tablename__ = "performance_reports"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    interview_id = db.Column(db.Integer, db.ForeignKey("interviews.id", ondelete="CASCADE"), nullable=False, unique=True, index=True)
    overall_score = db.Column(db.Float, nullable=False, default=0.0)
    dimension_scores = db.Column(db.Text, nullable=False, default="{}")
    strengths = db.Column(db.Text, nullable=False, default="[]")
    weaknesses = db.Column(db.Text, nullable=False, default="[]")
    recommendations = db.Column(db.Text, nullable=False, default="{}")
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)

    def get_dimension_scores(self) -> dict:
        try:
            return json.loads(self.dimension_scores or "{}")
        except (ValueError, TypeError):
            return {}

    def get_strengths(self) -> list:
        try:
            return json.loads(self.strengths or "[]")
        except (ValueError, TypeError):
            return []

    def get_weaknesses(self) -> list:
        try:
            return json.loads(self.weaknesses or "[]")
        except (ValueError, TypeError):
            return []

    def get_recommendations(self) -> dict:
        try:
            return json.loads(self.recommendations or "{}")
        except (ValueError, TypeError):
            return {}

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "user_id": self.user_id,
            "interview_id": self.interview_id,
            "overall_score": round(self.overall_score, 1),
            "dimension_scores": self.get_dimension_scores(),
            "strengths": self.get_strengths(),
            "weaknesses": self.get_weaknesses(),
            "recommendations": self.get_recommendations(),
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
