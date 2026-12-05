import sqlite3
from pathlib import Path

import pytest

from vatem.db.connection import open_connection
from vatem.db.migrations import upgrade_database
from vatem.db.seed import seed_demo_data
from vatem.db.transactions import transaction
from vatem.repositories.admin import AdminRepository
from vatem.repositories.catalog import CatalogRepository
from vatem.repositories.enrollments import EnrollmentRepository
from vatem.repositories.users import UserRepository

MIGRATIONS = Path(__file__).resolve().parents[2] / "migrations"


@pytest.fixture
def connection(tmp_path):
    connection = open_connection(tmp_path / "repositories.db")
    upgrade_database(connection, MIGRATIONS)
    seed_demo_data(connection, "safe-test-password1")
    yield connection
    connection.close()


def test_user_repository_looks_up_case_insensitive_email(connection):
    user = UserRepository(connection).get_by_email("JAMIE@VATEM.EDU")

    assert user is not None
    assert user.first_name == "Jamie"
    assert user.role == "student"


def test_catalog_repository_maps_courses_and_section_occupancy(connection):
    courses = CatalogRepository(connection).list_courses()
    section = CatalogRepository(connection).list_sections_for_course("CS110")[0]

    assert {course.code for course in courses} == {
        "CS201", "CS110", "MATH120", "HUM210", "CS100", "MATH100",
        "ENG101", "GE102", "IT210", "NET210",
    }
    assert section.course_code == "CS110"
    assert section.live_taken == 1
    assert section.available_slots == 9


def test_catalog_repository_normalizes_section_days(connection):
    section_id = connection.execute(
        "SELECT id FROM sections WHERE course_code='CS110'"
    ).fetchone()[0]
    connection.execute("UPDATE sections SET days=? WHERE id=?", ("Mon, Wed", section_id))
    connection.commit()

    section = CatalogRepository(connection).get_section(section_id)

    assert section.days == ("Mon", "Wed")


def test_enrollment_repository_persists_and_reads_enrollment(connection):
    user = UserRepository(connection).get_by_email("jamie@vatem.edu")
    section = CatalogRepository(connection).list_sections_for_course("CS201")[0]

    enrollment = EnrollmentRepository(connection).add(user.id, section.id, "CS201")
    enrolled = EnrollmentRepository(connection).list_for_user(user.id)

    assert enrollment.course_code == "CS201"
    assert {item.course_code for item in enrolled} == {"CS110", "CS201", "MATH120"}


def test_enrollment_repository_enforces_one_course_per_user(connection):
    user = UserRepository(connection).get_by_email("jamie@vatem.edu")
    sections = CatalogRepository(connection).list_sections_for_course("CS201")

    EnrollmentRepository(connection).add(user.id, sections[0].id, "CS201")
    with pytest.raises(sqlite3.IntegrityError):
        EnrollmentRepository(connection).add(user.id, sections[1].id, "CS201")


def test_enrollment_repository_rejects_section_course_mismatch(connection):
    user = UserRepository(connection).get_by_email("jamie@vatem.edu")
    section = CatalogRepository(connection).list_sections_for_course("CS201")[0]

    with pytest.raises(sqlite3.IntegrityError):
        EnrollmentRepository(connection).add(user.id, section.id, "HUM210")


def test_admin_repository_lists_students_and_filters_search(connection):
    students = AdminRepository(connection).list_students("jamie")
    all_students = AdminRepository(connection).list_students("")

    assert [student.email for student in students] == ["jamie@vatem.edu"]
    assert all(student.role == "student" for student in all_students)


def test_transaction_rolls_back_on_error(connection):
    with pytest.raises(RuntimeError):
        with transaction(connection):
            connection.execute(
                "INSERT INTO users (first_name,last_name,email,password_hash) VALUES (?,?,?,?)",
                ("Rollback", "User", "rollback@example.test", "hash"),
            )
            raise RuntimeError("force rollback")

    assert (
        connection.execute(
            "SELECT COUNT(*) FROM users WHERE email=?", ("rollback@example.test",)
        ).fetchone()[0]
        == 0
    )



def test_instructor_roster_projection_contains_only_necessary_fields(connection):
    student = UserRepository(connection).get_by_email("jamie@vatem.edu")
    section_id = connection.execute(
        "SELECT id FROM sections WHERE course_code='CS110' AND label='A'"
    ).fetchone()[0]
    roster = EnrollmentRepository(connection).list_roster_students_for_section(section_id)
    assert roster
    keys = set(roster[0].keys())
    assert {"first_name", "last_name", "student_id", "program"} <= keys
    assert "email" not in keys
    assert "phone" not in keys
