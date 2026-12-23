import io
from reportlab.pdfgen import canvas
from tests.conftest import register_user


def build_sample_pdf_bytes(lines: list[str]) -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    y = 760
    for line in lines:
        c.drawString(50, y, line)
        y -= 20
    c.save()
    buf.seek(0)
    return buf.read()


def test_resume_pdf_upload_extraction_and_linked_interview(client):
    register_user(client, "Henry", "henry@example.com", "Password123")

    pdf_bytes = build_sample_pdf_bytes([
        "Henry Candidate",
        "Technical Skills",
        "Python, Flask, SQL, MySQL, Machine Learning, Docker, Git",
        "Education",
        "B.S. in Computer Science, State University",
        "Projects",
        "Built a Flask REST API with MySQL for smart analytics",
        "Experience",
        "Software Engineering Intern at TechCorp",
    ])

    upload_res = client.post(
        "/api/resume/upload",
        data={
            "target_role": "Python Developer",
            "resume": (io.BytesIO(pdf_bytes), "henry_resume.pdf"),
        },
        content_type="multipart/form-data",
    )
    assert upload_res.status_code == 201
    resume_data = upload_res.get_json()["resume"]
    resume_id = resume_data["id"]

    skills = resume_data["extracted_skills"]
    assert "Python" in skills
    assert "SQL" in skills
    assert "Machine Learning" in skills

    # Dedicated analysis page loads
    assert client.get(f"/resume/{resume_id}/analysis").status_code == 200

    # Create interview linked to resume and verify fallback question references resume skills
    iv_res = client.post(
        "/api/interview/create",
        json={
            "job_role": "Python Developer",
            "interview_type": "Technical Interview",
            "difficulty": "Intermediate",
            "interview_mode": "Text-Based Interview",
            "total_questions": 5,
            "resume_id": resume_id,
        },
    )
    assert iv_res.status_code == 201
    iv_id = iv_res.get_json()["interview"]["id"]

    gen_res = client.post(
        f"/api/interview/{iv_id}/generate-questions",
        json={"force_fallback": True},
    )
    assert gen_res.status_code == 200
    questions = gen_res.get_json()["questions"]
    assert any("resume" in q["topic_tag"].lower() or "python" in q["question_text"].lower() for q in questions)


def test_resume_rejects_non_pdf_files(client):
    register_user(client, "Ivy", "ivy@example.com", "Password123")

    bad_ext = client.post(
        "/api/resume/upload",
        data={"resume": (io.BytesIO(b"hello world"), "notes.txt")},
        content_type="multipart/form-data",
    )
    assert bad_ext.status_code == 400

    fake_pdf = client.post(
        "/api/resume/upload",
        data={"resume": (io.BytesIO(b"not actually a pdf"), "fake.pdf")},
        content_type="multipart/form-data",
    )
    assert fake_pdf.status_code == 400
