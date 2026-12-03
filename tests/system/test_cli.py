from pathlib import Path

from werkzeug.security import check_password_hash, generate_password_hash

from vatem import create_app
from vatem.web.database import get_db

MIGRATIONS = Path(__file__).resolve().parents[1] / "migrations"


def test_create_admin_command_creates_account(app):
    result = app.test_cli_runner().invoke(
        args=["create-admin", "--email", "newadmin@example.test"],
        input="long-admin-password\nlong-admin-password\nSystem\nOperator\n",
    )

    assert result.exit_code == 0, result.output
    with app.app_context():
        admin = get_db().execute(
            "SELECT role, password_hash FROM users WHERE email=?", ("newadmin@example.test",)
        ).fetchone()
    assert admin[0] == "admin"
    assert check_password_hash(admin[1], "long-admin-password")


def test_create_instructor_command_creates_account(app):
    result = app.test_cli_runner().invoke(
        args=["create-instructor", "--email", "newinstructor@example.test"],
        input="long-instructor-password\nlong-instructor-password\nTaylor\nReed\n",
    )

    assert result.exit_code == 0, result.output
    with app.app_context():
        instructor = get_db().execute(
            "SELECT role, password_hash FROM users WHERE email=?",
            ("newinstructor@example.test",),
        ).fetchone()
    assert instructor[0] == "instructor"
    assert check_password_hash(instructor[1], "long-instructor-password")


def test_create_admin_command_promotes_existing_student_without_removing_enrollments(app):
    with app.app_context():
        connection = get_db()
        connection.execute(
            "INSERT INTO users (first_name,last_name,email,password_hash) VALUES (?,?,?,?)",
            ("Existing", "Student", "existing@example.test", generate_password_hash("oldpass1")),
        )
        student_id = connection.execute(
            "SELECT id FROM users WHERE email=?", ("existing@example.test",)
        ).fetchone()[0]
        section_id = connection.execute(
            "SELECT id FROM sections WHERE course_code='HUM210'"
        ).fetchone()[0]
        connection.execute(
            "INSERT INTO enrollments (user_id,section_id,course_code) VALUES (?,?,?)",
            (student_id, section_id, "HUM210"),
        )
        connection.commit()

    result = app.test_cli_runner().invoke(
        args=["create-admin", "--email", "existing@example.test"],
        input="new-admin-password\nnew-admin-password\n\n\n",
    )

    assert result.exit_code == 0, result.output
    with app.app_context():
        user = get_db().execute(
            "SELECT role, password_hash FROM users WHERE id=?", (student_id,)
        ).fetchone()
        enrollment_count = get_db().execute(
            "SELECT COUNT(*) FROM enrollments WHERE user_id=?", (student_id,)
        ).fetchone()[0]
    assert user[0] == "admin"
    assert check_password_hash(user[1], "new-admin-password")
    assert enrollment_count == 1


def test_create_admin_command_rejects_short_password(app):
    result = app.test_cli_runner().invoke(
        args=["create-admin", "--email", "short@example.test"],
        input="short\nshort\n",
    )

    assert result.exit_code != 0
    assert "12 characters" in result.output


def test_create_admin_command_refuses_unmigrated_database(tmp_path):
    app = create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "test-secret",
            "DATABASE_PATH": tmp_path / "unmigrated.db",
            "MIGRATIONS_PATH": MIGRATIONS,
        }
    )

    result = app.test_cli_runner().invoke(
        args=["create-admin", "--email", "admin@example.test"],
    )

    assert result.exit_code != 0
    assert "migrations" in result.output.lower()
