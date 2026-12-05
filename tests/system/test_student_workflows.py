import re

from vatem.web.database import get_db


def csrf_token(client, path):
    response = client.get(path)
    assert response.status_code == 200
    match = re.search(rb'name="csrf_token" value="([^"]+)"', response.data)
    assert match, f"CSRF token missing from {path}"
    return match.group(1).decode()


def login_as_student(client):
    token = csrf_token(client, "/login")
    response = client.post(
        "/login",
        data={
            "csrf_token": token,
            "email": "jamie@vatem.edu",
            "password": "safe-test-password1",
        },
    )
    assert response.status_code == 302


def test_student_can_enroll_and_drop_a_course(client):
    login_as_student(client)
    token = csrf_token(client, "/courses/HUM210")

    enrolled = client.post(
        "/courses/HUM210/enroll",
        data={"csrf_token": token, "section_id": "5"},
        follow_redirects=True,
    )

    assert enrolled.status_code == 200
    assert b"enrolled" in enrolled.data.lower()
    token = csrf_token(client, "/enrolled")
    dropped = client.post(
        "/enrolled/HUM210/drop",
        data={"csrf_token": token},
        follow_redirects=True,
    )
    assert dropped.status_code == 200
    assert b"dropped" in dropped.data.lower()


def test_student_enrollment_reports_schedule_conflict(client):
    login_as_student(client)
    token = csrf_token(client, "/courses/CS201?section=2")

    response = client.post(
        "/courses/CS201/enroll",
        data={"csrf_token": token, "section_id": "2"},
        follow_redirects=True,
    )

    assert response.status_code == 200
    assert b"conflict" in response.data.lower()


def test_enrolled_course_detail_keeps_drop_action(client):
    login_as_student(client)

    response = client.get("/courses/CS110")

    assert response.status_code == 200
    assert b"Drop course" in response.data
    assert b"/enrolled/CS110/drop" in response.data


def test_student_can_update_profile(client):
    login_as_student(client)
    token = csrf_token(client, "/profile")

    response = client.post(
        "/profile",
        data={"csrf_token": token, "address": "12 Mabini St"},
        follow_redirects=True,
    )

    assert response.status_code == 200
    assert b"12 Mabini St" in response.data


def test_student_cannot_open_instructor_workspace(client):
    login_as_student(client)

    assert client.get("/instructor").status_code == 403


def test_student_cannot_enroll_without_verified_prerequisite(client, app):
    login_as_student(client)
    with app.app_context():
        connection = get_db()
        connection.execute(
            "UPDATE courses SET prerequisite='CS110', year_level=2, eligible_programs='BS Computer Science' WHERE code='CS201'"
        )
        connection.commit()
    token = csrf_token(client, "/courses/CS201")
    response = client.post(
        "/courses/CS201/enroll",
        data={"csrf_token": token, "section_id": "1"},
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert b"Complete the prerequisite" in response.data


def test_student_must_meet_course_year_level(client, app):
    login_as_student(client)
    with app.app_context():
        connection = get_db()
        connection.execute(
            "UPDATE courses SET prerequisite=NULL, year_level=3, eligible_programs=NULL WHERE code='CS201'"
        )
        connection.commit()
    token = csrf_token(client, "/courses/CS201")
    response = client.post(
        "/courses/CS201/enroll",
        data={"csrf_token": token, "section_id": "1"},
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert b"year level does not meet" in response.data


def test_student_must_be_in_an_eligible_program(client, app):
    login_as_student(client)
    with app.app_context():
        connection = get_db()
        connection.execute(
            "UPDATE courses SET prerequisite=NULL, year_level=2, eligible_programs='BS Information Technology' WHERE code='CS201'"
        )
        connection.commit()
    token = csrf_token(client, "/courses/CS201")
    response = client.post(
        "/courses/CS201/enroll",
        data={"csrf_token": token, "section_id": "1"},
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert b"academic program is not eligible" in response.data
