import re

from werkzeug.security import generate_password_hash

from vatem.web.database import get_db


def csrf_token(client, path):
    response = client.get(path)
    assert response.status_code == 200
    match = re.search(rb'name="csrf_token" value="([^"]+)"', response.data)
    assert match, f"CSRF token missing from {path}"
    return match.group(1).decode()


def login_as_admin(client):
    token = csrf_token(client, "/login")
    response = client.post(
        "/login",
        data={"csrf_token": token, "email": "admin@example.test", "password": "admin123"},
    )
    assert response.status_code == 302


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
    return response


def test_student_cannot_open_admin_pages(client):
    token = csrf_token(client, "/login")
    client.post(
        "/login",
        data={
            "csrf_token": token,
            "email": "jamie@vatem.edu",
            "password": "safe-test-password1",
        },
    )

    assert client.get("/admin").status_code == 403


def test_admin_cannot_open_student_workflows(client):
    login_as_admin(client)

    assert client.get("/dashboard").status_code == 403
    assert client.get("/courses").status_code == 403
    assert client.get("/calendar").status_code == 403
    assert client.get("/profile").status_code == 403


def test_instructor_is_routed_to_separate_workspace_and_cannot_enroll(client, app):
    response = login_as_instructor(client, app)

    assert response.headers["Location"].endswith("/instructor")
    assert client.get("/instructor").status_code == 200
    assert client.get("/dashboard").status_code == 403
    assert client.get("/courses").status_code == 403
    assert client.get("/calendar").status_code == 403
    assert client.get("/admin").status_code == 403


def test_admin_student_delete_does_not_delete_admin(client, app):
    login_as_admin(client)
    token = csrf_token(client, "/admin/students")

    response = client.post(
        "/admin/students/1/delete",
        data={"csrf_token": token},
        follow_redirects=True,
    )

    assert response.status_code == 200
    with app.app_context():
        admin = (
            get_db()
            .execute("SELECT role FROM users WHERE email=?", ("admin@example.test",))
            .fetchone()
        )
    assert admin[0] == "admin"


def test_admin_can_remove_an_enrollment(client, app):
    login_as_admin(client)
    with app.app_context():
        enrollment_id = get_db().execute("SELECT id FROM enrollments LIMIT 1").fetchone()[0]
    token = csrf_token(client, "/admin/enrollments")

    response = client.post(
        f"/admin/enrollments/{enrollment_id}/delete",
        data={"csrf_token": token},
        follow_redirects=True,
    )

    assert response.status_code == 200
    with app.app_context():
        assert (
            get_db()
            .execute("SELECT COUNT(*) FROM enrollments WHERE id=?", (enrollment_id,))
            .fetchone()[0]
            == 0
        )


def test_admin_can_assign_instructor_to_a_section(client, app):
    login_as_admin(client)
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
        connection.commit()
    token = csrf_token(client, "/admin/courses")

    response = client.post(
        "/admin/sections/3/assign-instructor",
        data={"csrf_token": token, "instructor_id": instructor_id},
        follow_redirects=True,
    )

    assert response.status_code == 200
    assert b"assignment updated" in response.data
    with app.app_context():
        assigned = get_db().execute(
            "SELECT instructor_id FROM sections WHERE id=3"
        ).fetchone()[0]
    assert assigned == instructor_id


def test_admin_duplicate_email_edit_is_reported_without_a_500(client, app):
    login_as_admin(client)
    token = csrf_token(client, "/admin/students/1/edit")

    response = client.post(
        "/admin/students/1/edit",
        data={
            "csrf_token": token,
            "first_name": "Jamie",
            "last_name": "Morgan",
            "email": "admin@example.test",
            "phone": "+639171234567",
            "program": "BS Computer Science",
        },
        follow_redirects=True,
    )

    assert response.status_code == 200
    assert b"already used by another account" in response.data
    with app.app_context():
        email = get_db().execute("SELECT email FROM users WHERE id=1").fetchone()[0]
    assert email == "jamie@vatem.edu"


def test_admin_can_create_edit_and_delete_course_and_section(client, app):
    login_as_admin(client)
    token = csrf_token(client, "/admin/courses/new")
    created = client.post(
        "/admin/courses/new",
        data={
            "csrf_token": token,
            "code": "QA210",
            "title": "Quality Assurance",
            "units": "3",
            "department": "Information Technology",
            "year_level": "2",
            "prerequisite": "CS100",
            "eligible_programs": "BS Information Technology",
            "description": "Software testing fundamentals.",
        },
        follow_redirects=True,
    )
    assert created.status_code == 200
    assert b"QA210" in created.data

    token = csrf_token(client, "/admin/courses/QA210/sections/new")
    created_section = client.post(
        "/admin/courses/QA210/sections/new",
        data={
            "csrf_token": token,
            "label": "A",
            "days": "Mon,Wed",
            "start": "09:00",
            "end": "10:30",
            "room": "IT Laboratory 3",
            "capacity": "25",
            "instructor_id": "",
        },
        follow_redirects=True,
    )
    assert created_section.status_code == 200
    with app.app_context():
        section_id = get_db().execute(
            "SELECT id FROM sections WHERE course_code='QA210' AND label='A'"
        ).fetchone()[0]

    token = csrf_token(client, f"/admin/sections/{section_id}/edit")
    updated_section = client.post(
        f"/admin/sections/{section_id}/edit",
        data={
            "csrf_token": token,
            "label": "B",
            "days": "Tue,Thu",
            "start": "10:00",
            "end": "11:30",
            "room": "IT Laboratory 4",
            "capacity": "28",
            "instructor_id": "",
        },
        follow_redirects=True,
    )
    assert updated_section.status_code == 200
    with app.app_context():
        saved = get_db().execute(
            "SELECT label, days, capacity FROM sections WHERE id=?", (section_id,)
        ).fetchone()
    assert tuple(saved) == ("B", "Tue,Thu", 28)

    token = csrf_token(client, "/admin/courses")
    deleted_section = client.post(
        f"/admin/sections/{section_id}/delete",
        data={"csrf_token": token},
        follow_redirects=True,
    )
    assert deleted_section.status_code == 200
    token = csrf_token(client, "/admin/courses")
    deleted_course = client.post(
        "/admin/courses/QA210/delete",
        data={"csrf_token": token},
        follow_redirects=True,
    )
    assert deleted_course.status_code == 200
    with app.app_context():
        assert get_db().execute(
            "SELECT COUNT(*) FROM courses WHERE code='QA210'"
        ).fetchone()[0] == 0


def test_admin_can_mark_verified_completed_courses(client, app):
    login_as_admin(client)
    token = csrf_token(client, "/admin/students/1/edit")
    response = client.post(
        "/admin/students/1/edit",
        data={
            "csrf_token": token,
            "first_name": "Jamie",
            "last_name": "Morgan",
            "email": "jamie@vatem.edu",
            "phone": "+639171234567",
            "program": "BS Computer Science",
            "year_level": "2",
            "completed_course_codes": ["CS100", "MATH100", "CS110"],
        },
        follow_redirects=True,
    )
    assert response.status_code == 200
    with app.app_context():
        completed = get_db().execute(
            "SELECT course_code FROM completed_courses WHERE user_id=1 ORDER BY course_code"
        ).fetchall()
    assert [row[0] for row in completed] == ["CS100", "CS110", "MATH100"]



def test_admin_can_create_edit_and_delete_unassigned_instructor(client, app):
    login_as_admin(client)
    token = csrf_token(client, "/admin/instructors")
    created = client.post(
        "/admin/instructors",
        data={
            "csrf_token": token,
            "first_name": "Taylor",
            "last_name": "Reed",
            "email": "taylor.reed@example.test",
            "password": "temporary-instructor-123",
        },
        follow_redirects=True,
    )
    assert created.status_code == 200
    assert b"Instructor account created successfully" in created.data

    with app.app_context():
        instructor_id = get_db().execute(
            "SELECT id FROM users WHERE email=?", ("taylor.reed@example.test",)
        ).fetchone()[0]

    token = csrf_token(client, f"/admin/instructors/{instructor_id}/edit")
    edited = client.post(
        f"/admin/instructors/{instructor_id}/edit",
        data={
            "csrf_token": token,
            "first_name": "Taylor A.",
            "last_name": "Reed",
            "email": "taylor.a.reed@example.test",
        },
        follow_redirects=True,
    )
    assert edited.status_code == 200
    assert b"Instructor account updated" in edited.data

    token = csrf_token(client, "/admin/instructors")
    deleted = client.post(
        f"/admin/instructors/{instructor_id}/delete",
        data={"csrf_token": token},
        follow_redirects=True,
    )
    assert deleted.status_code == 200
    with app.app_context():
        assert get_db().execute(
            "SELECT COUNT(*) FROM users WHERE id=?", (instructor_id,)
        ).fetchone()[0] == 0


def test_admin_rejects_instructor_schedule_overlap(client, app):
    login_as_admin(client)
    with app.app_context():
        connection = get_db()
        connection.execute(
            "INSERT INTO users (first_name,last_name,email,password_hash,role) VALUES (?,?,?,?, 'instructor')",
            ("Taylor", "Reed", "schedule-instructor@example.test", generate_password_hash("safe-instructor-password1")),
        )
        instructor_id = connection.execute(
            "SELECT id FROM users WHERE email=?", ("schedule-instructor@example.test",)
        ).fetchone()[0]
        connection.commit()
        # Section CS110/A (seeded Mon,Wed 09:00–10:30).
        first_section = connection.execute(
            "SELECT id FROM sections WHERE course_code='CS110' AND label='A'"
        ).fetchone()[0]
        # Section CS201/B (seeded Mon,Wed 09:00–10:30), which overlaps.
        second_section = connection.execute(
            "SELECT id FROM sections WHERE course_code='CS201' AND label='B'"
        ).fetchone()[0]

    token = csrf_token(client, "/admin/courses")
    first = client.post(
        f"/admin/sections/{first_section}/assign-instructor",
        data={"csrf_token": token, "instructor_id": str(instructor_id)},
        follow_redirects=True,
    )
    assert first.status_code == 200

    token = csrf_token(client, "/admin/courses")
    second = client.post(
        f"/admin/sections/{second_section}/assign-instructor",
        data={"csrf_token": token, "instructor_id": str(instructor_id)},
        follow_redirects=True,
    )
    assert second.status_code == 200
    assert b"schedule" in second.data.lower()
    with app.app_context():
        assert get_db().execute(
            "SELECT instructor_id FROM sections WHERE id=?", (second_section,)
        ).fetchone()[0] is None


def test_admin_student_update_rejects_invalid_program_and_year_level(client, app):
    login_as_admin(client)
    token = csrf_token(client, "/admin/students/1/edit")
    response = client.post(
        "/admin/students/1/edit",
        data={
            "csrf_token": token,
            "first_name": "Jamie",
            "last_name": "Morgan",
            "email": "jamie@vatem.edu",
            "phone": "+639171234567",
            "program": "BS Nursing",
            "year_level": "8",
        },
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert b"valid academic program" in response.data
    with app.app_context():
        saved = get_db().execute(
            "SELECT program, year_level FROM users WHERE id=1"
        ).fetchone()
    assert tuple(saved) == ("BS Computer Science", 2)


def test_instructor_roster_does_not_expose_student_contact_details(client, app):
    response = login_as_instructor(client, app)
    assert response.status_code == 302
    with app.app_context():
        connection = get_db()
        instructor_id = connection.execute(
            "SELECT id FROM users WHERE email=?", ("taylor@example.test",)
        ).fetchone()[0]
        section_id = connection.execute(
            "SELECT id FROM sections WHERE course_code='CS110' AND label='A'"
        ).fetchone()[0]
        connection.execute(
            "UPDATE sections SET instructor_id=? WHERE id=?", (instructor_id, section_id)
        )
        connection.commit()
    page = client.get(f"/instructor/sections/{section_id}")
    assert page.status_code == 200
    assert b"Jamie Morgan" in page.data
    assert b"jamie@vatem.edu" not in page.data
    assert b"+639171234567" not in page.data


def test_admin_cannot_delete_instructor_while_sections_are_assigned(client, app):
    login_as_admin(client)
    with app.app_context():
        connection = get_db()
        connection.execute(
            "INSERT INTO users (first_name,last_name,email,password_hash,role) VALUES (?,?,?,?, 'instructor')",
            ("Jordan", "Lee", "jordan.lee@example.test", generate_password_hash("safe-instructor-password1")),
        )
        instructor_id = connection.execute(
            "SELECT id FROM users WHERE email=?", ("jordan.lee@example.test",)
        ).fetchone()[0]
        section_id = connection.execute(
            "SELECT id FROM sections WHERE course_code='CS110' AND label='A'"
        ).fetchone()[0]
        connection.execute(
            "UPDATE sections SET instructor_id=? WHERE id=?", (instructor_id, section_id)
        )
        connection.commit()

    token = csrf_token(client, "/admin/instructors")
    response = client.post(
        f"/admin/instructors/{instructor_id}/delete",
        data={"csrf_token": token},
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert b"Reassign those sections" in response.data
    with app.app_context():
        assert get_db().execute(
            "SELECT role FROM users WHERE id=?", (instructor_id,)
        ).fetchone()[0] == "instructor"


def test_admin_course_form_keeps_submitted_values_after_validation_error(client):
    login_as_admin(client)
    token = csrf_token(client, "/admin/courses/new")
    response = client.post(
        "/admin/courses/new",
        data={
            "csrf_token": token,
            "code": "BAD!",
            "title": "Advanced Systems Design",
            "units": "3",
            "department": "Information Technology",
            "year_level": "2",
            "prerequisite": "CS100",
            "eligible_programs": ["BS Information Technology"],
            "description": "Preserve these values after validation fails.",
        },
    )
    assert response.status_code == 200
    assert b"Advanced Systems Design" in response.data
    assert b'value="BAD!"' in response.data
    assert b'checked' in response.data


def test_admin_section_edit_rejects_instructor_schedule_overlap(client, app):
    login_as_admin(client)
    with app.app_context():
        connection = get_db()
        connection.execute(
            "INSERT INTO users (first_name,last_name,email,password_hash,role) VALUES (?,?,?,?, 'instructor')",
            ("Morgan", "Park", "morgan.park@example.test", generate_password_hash("safe-instructor-password1")),
        )
        instructor_id = connection.execute(
            "SELECT id FROM users WHERE email=?", ("morgan.park@example.test",)
        ).fetchone()[0]
        first_section = connection.execute(
            "SELECT id FROM sections WHERE course_code='CS110' AND label='A'"
        ).fetchone()[0]
        second_section = connection.execute(
            "SELECT id FROM sections WHERE course_code='CS201' AND label='B'"
        ).fetchone()[0]
        connection.execute(
            "UPDATE sections SET instructor_id=? WHERE id=?", (instructor_id, first_section)
        )
        connection.commit()

    token = csrf_token(client, f"/admin/sections/{second_section}/edit")
    response = client.post(
        f"/admin/sections/{second_section}/edit",
        data={
            "csrf_token": token,
            "label": "B",
            "days": "Mon,Wed",
            "start": "09:00",
            "end": "10:30",
            "room": "Computing Hall 208",
            "capacity": "30",
            "instructor_id": str(instructor_id),
        },
    )
    assert response.status_code == 200
    assert b"schedule" in response.data.lower()
    with app.app_context():
        assert get_db().execute(
            "SELECT instructor_id FROM sections WHERE id=?", (second_section,)
        ).fetchone()[0] is None
