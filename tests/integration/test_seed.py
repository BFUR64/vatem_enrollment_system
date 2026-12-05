from pathlib import Path

from werkzeug.security import check_password_hash, generate_password_hash

from vatem.db.connection import open_connection
from vatem.db.migrations import upgrade_database
from vatem.db.seed import seed_demo_data

MIGRATIONS = Path(__file__).resolve().parents[2] / "migrations"


def test_seed_demo_data_is_explicit_and_repeatable(tmp_path):
    connection = open_connection(tmp_path / "seed.db")
    upgrade_database(connection, MIGRATIONS)

    seed_demo_data(connection, "safe-test-password1")
    seed_demo_data(connection, "safe-test-password1")

    user = connection.execute(
        "SELECT email, password_hash, role FROM users WHERE email=?",
        ("jamie@vatem.edu",),
    ).fetchone()
    assert user[0] == "jamie@vatem.edu"
    assert check_password_hash(user[1], "safe-test-password1")
    assert user[2] == "student"
    instructor = connection.execute(
        "SELECT email, role FROM users WHERE email=?", ("instructor@vatem.edu",)
    ).fetchone()
    assert tuple(instructor) == ("instructor@vatem.edu", "instructor")
    assert connection.execute(
        "SELECT instructor_id FROM sections WHERE course_code='CS110'"
    ).fetchone()[0] == instructor_id(connection)
    assert connection.execute("SELECT COUNT(*) FROM courses").fetchone()[0] == 10
    assert connection.execute("SELECT COUNT(*) FROM sections").fetchone()[0] == 13
    assert connection.execute(
        "SELECT COUNT(*) FROM completed_courses WHERE user_id=(SELECT id FROM users WHERE email='jamie@vatem.edu')"
    ).fetchone()[0] == 2
    assert connection.execute("SELECT COUNT(*) FROM enrollments").fetchone()[0] == 2
    connection.close()


def test_seed_demo_data_does_not_demote_existing_privileged_account(tmp_path):
    connection = open_connection(tmp_path / "seed-role.db")
    upgrade_database(connection, MIGRATIONS)
    connection.execute(
        "INSERT INTO users (first_name,last_name,email,password_hash,role) VALUES (?,?,?,?,?)",
        (
            "Existing",
            "Admin",
            "instructor@vatem.edu",
            generate_password_hash("admin-password"),
            "admin",
        ),
    )
    connection.commit()

    seed_demo_data(connection, "safe-test-password1")

    role = connection.execute(
        "SELECT role FROM users WHERE email=?", ("instructor@vatem.edu",)
    ).fetchone()[0]
    assigned = connection.execute(
        "SELECT instructor_id FROM sections WHERE course_code='CS110'"
    ).fetchone()[0]
    assert role == "admin"
    assert assigned is None
    connection.close()


def instructor_id(connection):
    return connection.execute(
        "SELECT id FROM users WHERE email=?", ("instructor@vatem.edu",)
    ).fetchone()[0]
