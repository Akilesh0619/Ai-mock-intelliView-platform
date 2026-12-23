import os
import re
import uuid
from pypdf import PdfReader
from werkzeug.datastructures import FileStorage
from werkzeug.utils import secure_filename
from services.gemini_service import GeminiError, call_gemini_json, is_gemini_configured

MAX_RESUME_BYTES = 5 * 1024 * 1024  # 5 MB

KNOWN_SKILLS = [
    "Python", "Java", "JavaScript", "TypeScript", "C++", "C#", "Go", "Rust", "SQL",
    "MySQL", "PostgreSQL", "MongoDB", "SQLite", "Redis", "HTML", "HTML5", "CSS", "CSS3",
    "Bootstrap", "Tailwind CSS", "React", "Angular", "Vue.js", "Next.js", "Node.js",
    "Express.js", "Flask", "Django", "FastAPI", "Spring Boot", "Hibernate",
    "Pandas", "NumPy", "Scikit-learn", "TensorFlow", "PyTorch", "Keras",
    "Machine Learning", "Deep Learning", "NLP", "Computer Vision", "Data Analysis",
    "Data Visualization", "Tableau", "Power BI", "Matplotlib", "Seaborn", "Excel",
    "Statistics", "Probability", "A/B Testing", "ETL", "Spark", "Hadoop",
    "Docker", "Kubernetes", "AWS", "Azure", "GCP", "Git", "GitHub", "CI/CD",
    "Linux", "REST API", "GraphQL", "Microservices", "System Design", "Unit Testing",
    "Pytest", "JUnit", "Selenium", "Agile", "Scrum", "LLM", "Generative AI", "RAG",
]

ROLE_CORE_SKILLS = {
    "Python Developer": ["Python", "Flask", "Django", "SQL", "REST API", "Git", "Pytest", "Docker"],
    "Java Developer": ["Java", "Spring Boot", "Hibernate", "SQL", "REST API", "JUnit", "Git", "Docker"],
    "Web Developer": ["HTML", "CSS", "JavaScript", "REST API", "SQL", "Git", "Bootstrap", "Responsive Design"],
    "Frontend Developer": ["HTML", "CSS", "JavaScript", "TypeScript", "React", "Git", "Tailwind CSS", "Unit Testing"],
    "Backend Developer": ["Python", "Java", "Node.js", "SQL", "REST API", "Docker", "Redis", "Microservices"],
    "Data Analyst": ["SQL", "Python", "Excel", "Data Visualization", "Tableau", "Power BI", "Statistics", "Pandas"],
    "Data Scientist": ["Python", "SQL", "Machine Learning", "Statistics", "Pandas", "NumPy", "Scikit-learn", "A/B Testing"],
    "AI/ML Engineer": ["Python", "Machine Learning", "Deep Learning", "PyTorch", "TensorFlow", "Docker", "LLM", "RAG"],
    "Software Engineer": ["Python", "Java", "SQL", "Git", "System Design", "Unit Testing", "REST API", "Docker"],
    "Full Stack Developer": ["HTML", "CSS", "JavaScript", "React", "Python", "Flask", "SQL", "REST API"],
}


def validate_pdf_upload(file_storage: FileStorage | None) -> tuple[bool, str]:
    if not file_storage or not file_storage.filename:
        return False, "Please select a PDF resume file to upload."
    filename = secure_filename(file_storage.filename)
    if not filename or "." not in filename:
        return False, "Invalid filename. Please upload a valid .pdf file."
    ext = filename.rsplit(".", 1)[1].lower()
    if ext != "pdf":
        return False, "Only PDF (.pdf) resume files are supported."

    stream = file_storage.stream
    pos = stream.tell()
    header = stream.read(5)
    stream.seek(0, os.SEEK_END)
    size = stream.tell()
    stream.seek(pos)

    if size == 0:
        return False, "The uploaded PDF file is empty."
    if size > MAX_RESUME_BYTES:
        return False, "Resume PDF exceeds the 5 MB file size limit."
    if header != b"%PDF-":
        return False, "Uploaded file is not a valid PDF document."
    return True, ""


def save_uploaded_pdf(file_storage: FileStorage, upload_folder: str) -> tuple[str, str, str]:
    os.makedirs(upload_folder, exist_ok=True)
    original_name = secure_filename(file_storage.filename or "resume.pdf")
    stored_name = f"{uuid.uuid4().hex}_{original_name}"
    full_path = os.path.join(upload_folder, stored_name)
    file_storage.save(full_path)
    return original_name, stored_name, full_path


def extract_text_from_pdf(file_path: str) -> str:
    try:
        reader = PdfReader(file_path)
        if reader.is_encrypted:
            raise ValueError("Encrypted PDFs cannot be processed. Please upload an unlocked PDF.")
        pages = []
        for page in reader.pages:
            text = page.extract_text() or ""
            if text.strip():
                pages.append(text.strip())
        combined = "\n\n".join(pages).strip()
        if not combined:
            raise ValueError("No selectable text could be extracted from this PDF. Please upload a text-based PDF resume.")
        return combined
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError(f"Failed to read PDF file: {exc}") from exc


def extract_skills_from_text(text: str) -> list[str]:
    found = []
    lowered = text.lower()
    for skill in KNOWN_SKILLS:
        escaped = re.escape(skill.lower())
        # Use word-ish boundaries that work with C++, C#, Node.js
        pattern = rf"(?<![a-z0-9]){escaped}(?![a-z0-9])"
        if re.search(pattern, lowered):
            found.append(skill)
    return found


def _extract_section_lines(text: str, headings: tuple[str, ...]) -> list[str]:
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    stop_headings = (
        "education", "experience", "work experience", "employment", "projects",
        "technical skills", "skills", "certifications", "achievements", "summary",
        "objective", "publications", "awards",
    )
    captured = []
    capturing = False
    for line in lines:
        clean_header = re.sub(r"[:\-\s]+$", "", line.lower())
        if clean_header in headings:
            capturing = True
            continue
        if capturing and clean_header in stop_headings and clean_header not in headings:
            break
        if capturing:
            captured.append(line)
            if len(captured) >= 12:
                break
    return captured


def _local_resume_analysis(text: str, target_role: str = "Software Engineer") -> tuple[list[str], str, dict]:
    skills = extract_skills_from_text(text)
    education = _extract_section_lines(text, ("education", "academic background", "qualifications"))
    projects = _extract_section_lines(text, ("projects", "academic projects", "personal projects", "key projects"))
    experience = _extract_section_lines(text, ("experience", "work experience", "employment", "internship", "internships"))

    expected = ROLE_CORE_SKILLS.get(target_role, ROLE_CORE_SKILLS["Software Engineer"])
    lowered_found = {s.lower() for s in skills}
    missing = [s for s in expected if s.lower() not in lowered_found]

    word_count = len(text.split())
    summary_parts = [f"Extracted {word_count} words from the uploaded PDF resume."]
    if skills:
        summary_parts.append(f"Identified {len(skills)} explicit technical skills including {', '.join(skills[:8])}.")
    else:
        summary_parts.append("Few standard technical skill keywords were matched; consider listing skills clearly in a Skills section.")
    if projects:
        summary_parts.append("Project details were detected in the resume.")
    if experience:
        summary_parts.append("Experience/internship entries were detected in the resume.")

    improvements = []
    if not projects:
        improvements.append("Add a dedicated Projects section detailing tools used and measurable outcomes.")
    if not re.search(r"\d+%|\d+\+|\b\d+\s*(users|requests|ms|seconds|hours|records)\b", text, re.I):
        improvements.append("Quantify impact where accurate (e.g., latency reduction, dataset size, or user counts).")
    if missing:
        improvements.append(f"For {target_role} roles, consider building or highlighting verifiable skills in: {', '.join(missing[:4])}.")
    if not skills:
        improvements.append("Include a clearly labeled Technical Skills section so ATS and interviewers can scan your stack quickly.")

    analysis = {
        "education": education,
        "projects": projects,
        "experience": experience,
        "missing_or_underrepresented_skills": missing,
        "improvements": improvements,
        "analysis_source": "local_nlp",
    }
    return skills, " ".join(summary_parts), analysis


def analyze_resume_text(text: str, target_role: str = "Software Engineer") -> tuple[list[str], str, dict]:
    """
    Analyze extracted resume text strictly grounded in the uploaded PDF content.
    Uses Gemini API when configured, with deterministic NLP extraction fallback.
    """
    local_skills, local_summary, local_analysis = _local_resume_analysis(text, target_role)

    if not is_gemini_configured():
        return local_skills, local_summary, local_analysis

    system_instruction = (
        "You are a factual Resume Analyzer for IntelliView AI. "
        "Extract ONLY information explicitly present in the provided resume text. "
        "NEVER invent or assume qualifications, degrees, companies, projects, or years of experience not in the text. "
        "Return strict JSON with keys: "
        "technical_skills (list of strings), education (list of strings), projects (list of strings), "
        "experience (list of strings), resume_summary (string), "
        "missing_or_underrepresented_skills (list of strings relevant to target role), "
        "improvements (list of actionable strings)."
    )

    prompt = (
        f"Target Job Role for gap comparison: {target_role}\n\n"
        f"Resume Text:\n{text[:10000]}\n\n"
        "Analyze only the content explicitly written above and return valid JSON."
    )

    try:
        ai_data = call_gemini_json(prompt=prompt, system_instruction=system_instruction, temperature=0.2)
        if not isinstance(ai_data, dict):
            raise GeminiError("invalid_schema", "Resume analysis response was not a JSON object.", 502)

        ai_skills = [str(s).strip() for s in (ai_data.get("technical_skills") or []) if str(s).strip()]
        # Merge deterministic exact matches + Gemini skills without duplicates (preserving case)
        merged_skills = []
        seen = set()
        for s in local_skills + ai_skills:
            if s.lower() not in seen:
                seen.add(s.lower())
                merged_skills.append(s)

        summary = str(ai_data.get("resume_summary") or local_summary).strip()
        analysis = {
            "education": [str(x).strip() for x in (ai_data.get("education") or local_analysis["education"]) if str(x).strip()],
            "projects": [str(x).strip() for x in (ai_data.get("projects") or local_analysis["projects"]) if str(x).strip()],
            "experience": [str(x).strip() for x in (ai_data.get("experience") or local_analysis["experience"]) if str(x).strip()],
            "missing_or_underrepresented_skills": [
                str(x).strip()
                for x in (ai_data.get("missing_or_underrepresented_skills") or local_analysis["missing_or_underrepresented_skills"])
                if str(x).strip()
            ],
            "improvements": [
                str(x).strip()
                for x in (ai_data.get("improvements") or local_analysis["improvements"])
                if str(x).strip()
            ],
            "analysis_source": "gemini_ai",
        }
        return merged_skills, summary, analysis
    except GeminiError:
        local_analysis["ai_note"] = "Analyzed using local NLP extraction because Gemini API was unavailable."
        return local_skills, local_summary, local_analysis
