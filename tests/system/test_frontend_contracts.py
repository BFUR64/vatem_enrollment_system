import re


def csrf_token(client, path):
    response = client.get(path)
    assert response.status_code == 200
    match = re.search(rb'name="csrf_token" value="([^"]+)"', response.data)
    assert match, f"CSRF token missing from {path}"
    return match.group(1).decode()


def login(client, email, password, path="/login"):
    token = csrf_token(client, path)
    response = client.post(
        "/login",
        data={"csrf_token": token, "email": email, "password": password},
    )
    assert response.status_code == 302


def test_login_page_uses_accessible_modern_auth_shell(client):
    response = client.get("/login")

    assert response.status_code == 200
    assert b'data-page="auth"' in response.data
    assert b'class="auth-card"' in response.data
    assert b'class="brand-mark"' in response.data
    assert b'<label for="email">Email address</label>' in response.data
    assert b'<label for="password">Password</label>' in response.data
    assert b"style.css" in response.data
    assert b"brand.svg" in response.data


def test_student_dashboard_surfaces_backend_catalog_state(client):
    login(client, "jamie@vatem.edu", "safe-test-password1")

    response = client.get("/dashboard")

    assert response.status_code == 200
    assert b'data-page="student-dashboard"' in response.data
    assert b"Welcome back, Jamie" in response.data
    assert b"CS110" in response.data
    assert b"MATH120" in response.data
    assert b"View course catalog" in response.data


def test_course_catalog_has_one_clear_action_and_backend_metadata(client):
    login(client, "jamie@vatem.edu", "safe-test-password1")

    response = client.get("/courses")

    assert response.status_code == 200
    assert b'data-page="course-catalog"' in response.data
    assert b"Data structures &amp; algorithms" in response.data
    assert b"3 units" in response.data
    assert b"2 sections" in response.data
    assert b"Choose a section" in response.data
    assert b"Select course" not in response.data
    assert b"View details" not in response.data


def test_calendar_renders_interactive_enrolled_blocks(client):
    login(client, "jamie@vatem.edu", "safe-test-password1")

    response = client.get("/calendar")

    assert response.status_code == 200
    assert b'data-page="calendar"' in response.data
    assert b"Weekly calendar" in response.data
    assert b'class="calendar-event"' in response.data
    assert b'href="/courses/CS110?section=3"' in response.data
    assert b'href="/courses/MATH120?section=4"' in response.data
    assert b"Mon" in response.data
    assert b"Tue" in response.data


def test_admin_dashboard_labels_backend_statistics(client):
    login(client, "admin@example.test", "admin123")

    response = client.get("/admin")

    assert response.status_code == 200
    assert b'data-page="admin-dashboard"' in response.data
    assert b"Registered students" in response.data
    assert b"Course catalog" in response.data
    assert b"Active sections" in response.data
    assert b"Enrollments" in response.data
