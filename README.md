# IntelliView AI – Smart Mock Interview Platform

IntelliView AI is a full-stack AI-powered mock interview platform built with **Flask**, **SQLAlchemy**, **MySQL**, **Google Gemini API**, **Bootstrap 5**, **Chart.js**, **PyPDF**, and the browser **Web Speech API**. It helps students, freshers, and job seekers prepare for technical, coding, HR, and behavioral interviews with structured evaluation and evidence-based skill gap analysis.

## Features

- **15 Complete Pages**: Landing page, Registration, Login, Forgot/Reset Password, Dashboard, Interview Setup, Text Interview, Voice Interview, Resume Upload, Resume Analysis, AI Evaluation, Performance Report, Interview History, Profile, and Settings.
- **Role-Aware Question Generation**: Supports 10 engineering & data roles across 4 interview categories and 3 difficulty levels using Google Gemini API, with a curated local fallback question bank if Gemini is unavailable.
- **Text & Voice Interview Modes**: Timed text editor with auto-saved progress and duplicate-submission protection, plus Web Speech API speech-to-text & SpeechSynthesis playback with editable transcript and manual fallback.
- **PDF Resume Analyzer**: Secure PDF upload (<= 5 MB, magic-header validated), `pypdf` text extraction, grounded skill/project/education/experience extraction, and resume-linked interview questioning.
- **5-Criteria AI Answer Evaluation**: Evaluates answers via Google Gemini on Technical Accuracy, Relevance, Completeness, Clarity, and Problem-Solving, generating Chart.js performance reports and evidence-based skill gap recommendations.
- **Security Controls**: Werkzeug password hashing, server-side input validation, CSRF token verification, user-scoped ownership authorization on every record, HTTP-only session cookies, and rate limiting on AI endpoints.

## Project Structure

```text
├── app.py                     # Flask application factory & CSRF/error handlers
├── wsgi.py                    # Production WSGI entry point
├── config.py                  # Environment-based configuration (MySQL / dev / test)
├── extensions.py              # SQLAlchemy instance
├── models.py                  # ORM models (users, interviews, questions, answers, resume_analysis, performance_reports)
├── schema.sql                 # MySQL database DDL
├── requirements.txt           # Python dependencies
├── .env.example               # Sample environment variables
├── routes/                    # Page routes & REST API blueprints
│   ├── pages.py
│   ├── auth.py
│   ├── dashboard.py
│   ├── interview.py
│   ├── resume.py
│   └── profile.py
├── services/                  # Business logic & AI integrations
│   ├── security.py
│   ├── gemini_service.py
│   ├── question_service.py
│   ├── evaluation_service.py
│   └── resume_service.py
├── templates/                 # 15 Jinja2 HTML templates + base & error pages
├── static/                    # CSS, modular JS, and SVG assets
├── uploads/                   # Uploaded PDF resumes (gitignored)
└── tests/                     # Automated pytest test suite
```

## Local Setup & Installation

### 1. Create a Virtual Environment & Install Dependencies

```bash
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# macOS/Linux:
# source .venv/bin/activate

pip install -r requirements.txt
```

### 2. Configure MySQL Database

Ensure MySQL Server is running, then run `schema.sql` to create the database and tables:

```bash
mysql -u root -p < schema.sql
```

*(Tables are also verified/created automatically via SQLAlchemy on app startup if the `intelliview_ai` database exists.)*

### 3. Configure Environment Variables

Copy `.env.example` to `.env` and fill in your credentials:

```bash
cp .env.example .env
```

Update `.env`:
- `SECRET_KEY`: A long random string for Flask session & CSRF signing.
- `MYSQL_HOST`, `MYSQL_PORT`, `MYSQL_USER`, `MYSQL_PASSWORD`, `MYSQL_DATABASE`: Your MySQL credentials.
- `GEMINI_API_KEY`: Your server-side Google Gemini API key from Google AI Studio (never exposed to frontend JavaScript).
- *(Optional quick local preview without MySQL)*: Set `USE_SQLITE=true` in `.env` to use a local SQLite database file instead of MySQL.

### 4. Run Locally

```bash
python app.py
```

Open `http://127.0.0.1:5000` in your browser (Chrome or Edge recommended for Web Speech API voice interviews).

## Running Automated Tests

```bash
python -m pytest -v
```

## Production Deployment

### One-Click / Git-Connected Cloud Hosting (Render or Railway)

The repository includes `render.yaml` (Render Blueprint) and `Procfile` (Railway/PaaS):

1. **Render**: In the Render Dashboard, choose **New + -> Blueprint** (or **Web Service**), connect this GitHub repo, and enter your `GEMINI_API_KEY` when prompted.
2. **Railway**: Create a new project from this GitHub repo (`Procfile` starts Gunicorn automatically) and set `FLASK_ENV=production`, `SECRET_KEY`, `SESSION_COOKIE_SECURE=true`, `GEMINI_API_KEY`, and `USE_SQLITE=true` (or `DATABASE_URL`).
3. **Database persistence note**: `USE_SQLITE=true` lets you launch quickly without an external database, but free/ephemeral container filesystems reset on redeploy. For persistent user accounts, interviews, and reports, configure a managed MySQL `DATABASE_URL`.

### Manual Server Deployment

1. Set `FLASK_ENV=production`, `SESSION_COOKIE_SECURE=true` (behind HTTPS), a strong `SECRET_KEY`, and production MySQL + `GEMINI_API_KEY` environment variables.
2. Serve using Gunicorn (Linux/macOS/containers) or Waitress (Windows):
   ```bash
   gunicorn -w 4 -b 0.0.0.0:8000 wsgi:app
   ```
3. Place Nginx or Caddy in front as a TLS-terminating reverse proxy and set `client_max_body_size 6M;` to match the 5 MB resume upload limit.
