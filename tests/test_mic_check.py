from tests.conftest import register_user


def test_microphone_check_rendered_on_voice_setup_settings_and_voice_interview(client):
    register_user(client, "Maya Voice", "maya@example.com", "Password123")

    for route in ["/interview/setup", "/settings"]:
        res = client.get(route)
        assert res.status_code == 200
        html = res.data.decode("utf-8")
        assert 'id="micCheckRoot"' in html
        assert 'id="micCheckStartBtn"' in html
        assert 'id="micCheckMeterBar"' in html
        assert "/static/js/mic_check.js" in html

    # Voice interview includes toggleable Microphone Check
    voice_iv = client.post(
        "/api/interview/create",
        json={
            "job_role": "Python Developer",
            "interview_type": "Technical Interview",
            "difficulty": "Beginner",
            "interview_mode": "Voice-Based Interview",
            "total_questions": 5,
        },
    )
    assert voice_iv.status_code == 201
    voice_id = voice_iv.get_json()["interview"]["id"]

    voice_res = client.get(f"/interview/{voice_id}/voice")
    assert voice_res.status_code == 200
    voice_html = voice_res.data.decode("utf-8")
    assert 'id="toggleMicCheckBtn"' in voice_html
    assert 'id="micCheckRoot"' in voice_html
    assert "/static/js/mic_check.js" in voice_html

    # Text interview does not include voice Microphone Check UI
    text_iv = client.post(
        "/api/interview/create",
        json={
            "job_role": "Python Developer",
            "interview_type": "Technical Interview",
            "difficulty": "Beginner",
            "interview_mode": "Text-Based Interview",
            "total_questions": 5,
        },
    )
    assert text_iv.status_code == 201
    text_id = text_iv.get_json()["interview"]["id"]

    text_res = client.get(f"/interview/{text_id}/text")
    assert text_res.status_code == 200
    assert 'id="micCheckRoot"' not in text_res.data.decode("utf-8")

    # Static JS asset is served
    js_res = client.get("/static/js/mic_check.js")
    assert js_res.status_code == 200
    assert b"window.IntelliView.MicCheck" in js_res.data
