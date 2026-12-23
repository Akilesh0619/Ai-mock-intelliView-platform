from tests.conftest import register_user


def test_all_pages_render_for_authenticated_user(client):
    for pub in ["/", "/login", "/register", "/forgot-password"]:
        assert client.get(pub).status_code == 200

    register_user(client, "Eve", "eve@example.com", "Password123")
    for route in [
        "/dashboard",
        "/interview/setup",
        "/resume",
        "/history",
        "/profile",
        "/settings",
    ]:
        res = client.get(route)
        assert res.status_code == 200, f"Expected 200 on {route}, got {res.status_code}"


def test_dashboard_empty_state_and_profile_settings(client):
    register_user(client, "Eve", "eve@example.com", "Password123")

    dash = client.get("/api/dashboard").get_json()
    assert dash["stats"]["total_interviews"] == 0
    assert dash["stats"]["average_score"] is None
    assert dash["recent_interviews"] == []

    prof_res = client.put(
        "/api/profile",
        json={
            "full_name": "Eve Updated",
            "preferred_role": "Data Scientist",
            "experience_level": "1-3 Years Experience",
            "bio": "Focused on Python and ML.",
        },
    )
    assert prof_res.status_code == 200
    assert prof_res.get_json()["user"]["preferred_role"] == "Data Scientist"

    set_res = client.put(
        "/api/settings",
        json={
            "theme": "dark",
            "voice_auto_read": False,
            "voice_rate": 1.2,
            "default_difficulty": "Advanced",
            "default_question_count": 10,
            "timer_seconds_per_question": 180,
        },
    )
    assert set_res.status_code == 200
    assert set_res.get_json()["settings"]["theme"] == "dark"
    assert set_res.get_json()["settings"]["default_question_count"] == 10
