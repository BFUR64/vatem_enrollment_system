import re

from werkzeug.security import generate_password_hash

from vatem.web.database import get_db


def csrf_token(client, path):
    response = client.get(path)
    assert response.status_code == 200
    match = re.search(rb'name="csrf_token" value="([^"]+)"', response.data)
    assert match, f"CSRF token missing from {path}"
    return match.group(1).decode()


def login_as_instructor(client, app):
    with app.app_context():
        connection = get_db()
        connection.execute(
            """
            INSERT INTO users (first_name,last_name,email,password_hash,role)
            VALUES (?,?,?,?, 'instructor')
            """,
            (
                "Taylor",
                "Reed",
                "taylor@example.test",
                generate_password_hash("safe-instructor-password1"),
            ),
        )
        instructor_id = connection.execute(
            "SELECT id FROM users WHERE email=?", ("taylor@example.test",)
        ).fetchone()[0]
        connection.execute(
            "UPDATE sections SET instructor_id=? WHERE course_code='CS110'",
            (instructor_id,),
        )
        connection.commit()
    token = csrf_token(client, "/login")
    response = client.post(
        "/login",
        data={
            "csrf_token": token,
            "email": "taylor@example.test",
            "password": "safe-instructor-password1",
        },
    )
    assert response.status_code == 302


def test_instructor_sees_assigned_sections_and_roster(client, app):
    login_as_instructor(client, app)

    dashboard = client.get("/instructor")
    roster = client.get("/instructor/sections/3")

    assert dashboard.status_code == 200
    assert b'data-page="instructor-dashboard"' in dashboard.data
    assert b"CS110" in dashboard.data
    assert b">1</strong>" in dashboard.data
    assert b"student" in dashboard.data
    assert roster.status_code == 200
    assert b'data-page="instructor-section"' in roster.data
    assert b"Jamie Morgan" in roster.data
    assert b"Class roster" in roster.data
    assert b"Choose a section" not in roster.data


def test_instructor_cannot_open_an_unassigned_section(client, app):
    login_as_instructor(client, app)

    assert client.get("/instructor/sections/1").status_code == 404
