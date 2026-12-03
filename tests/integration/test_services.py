from pathlib import Path

import pytest
from werkzeug.security import generate_password_hash

from vatem.db.connection import open_connection
from vatem.db.migrations import upgrade_database
from vatem.db.seed import seed_demo_data
from vatem.domain.validation import RegistrationInput
from vatem.repositories.admin import AdminRepository
from vatem.repositories.catalog import CatalogRepository
from vatem.repositories.enrollments import EnrollmentRepository
from vatem.repositories.users import UserRepository
from vatem.services.admin import AdminService
from vatem.services.enrollment import EnrollmentService
from vatem.services.errors import AuthorizationError, ConflictError

MIGRATIONS = Path(__file__).resolve().parents[2] / "migrations"


@pytest.fixture
def connection(tmp_path):
    connection = open_connection(tmp_path / "services.db")
    upgrade_database(connection, MIGRATIONS)
    seed_demo_data(connection, "safe-test-password1")
    yield connection
    connection.close()


def build_enrollment_service(connection):
    return EnrollmentService(
        connection,
        CatalogRepository(connection),
        EnrollmentRepository(connection),
    )


def test_enrollment_service_enrolls_allowed_section_and_blocks_duplicate(connection):
    user = UserRepository(connection).get_by_email("jamie@vatem.edu")
    section = CatalogRepository(connection).list_sections_for_course("CS201")[0]
    service = build_enrollment_service(connection)

    enrolled = service.enroll(user.id, section.id)
    duplicate = service.enroll(user.id, section.id)

    assert enrolled.code == "enrolled"
    assert enrolled.course_code == "CS201"
    assert duplicate.code == "duplicate_course"


def test_enrollment_service_rejects_schedule_conflict(connection):
    user = UserRepository(connection).get_by_email("jamie@vatem.edu")
    section = CatalogRepository(connection).list_sections_for_course("CS201")[1]

    result = build_enrollment_service(connection).enroll(user.id, section.id)

    assert result.code == "schedule_conflict"
    assert result.conflicting_course_code == "CS110"


def test_enrollment_service_rejects_full_section(connection):
    section = CatalogRepository(connection).list_sections_for_course("HUM210")[0]
    connection.execute("UPDATE sections SET base_taken=capacity WHERE id=?", (section.id,))
    connection.commit()
    user = UserRepository(connection).get_by_email("jamie@vatem.edu")

    result = build_enrollment_service(connection).enroll(user.id, section.id)

    assert result.code == "full"


def test_enrollment_service_allows_last_available_slot(connection):
    section = CatalogRepository(connection).list_sections_for_course("HUM210")[0]
    connection.execute(
        "UPDATE sections SET base_taken=capacity-1 WHERE id=?",
        (section.id,),
    )
    connection.commit()
    user = UserRepository(connection).get_by_email("jamie@vatem.edu")

    result = build_enrollment_service(connection).enroll(user.id, section.id)

    assert result.code == "enrolled"


def test_enrollment_service_reports_missing_section(connection):
    user = UserRepository(connection).get_by_email("jamie@vatem.edu")

    result = build_enrollment_service(connection).enroll(user.id, 9999)

    assert result.code == "missing"


class ExplodingEnrollmentRepository(EnrollmentRepository):
    def add(self, user_id, section_id, course_code):
        super().add(user_id, section_id, course_code)
        raise RuntimeError("simulated write failure")


def test_enrollment_service_rolls_back_when_insert_fails(connection):
    user = UserRepository(connection).get_by_email("jamie@vatem.edu")
    section = CatalogRepository(connection).list_sections_for_course("HUM210")[0]
    service = EnrollmentService(
        connection,
        CatalogRepository(connection),
        ExplodingEnrollmentRepository(connection),
    )

    with pytest.raises(RuntimeError):
        service.enroll(user.id, section.id)

    assert (
        connection.execute(
            "SELECT COUNT(*) FROM enrollments WHERE user_id=? AND course_code=?",
            (user.id, "HUM210"),
        ).fetchone()[0]
        == 0
    )


def test_admin_service_deletes_student_and_enrollments_but_not_admin(connection):
    admin_cursor = connection.execute(
        """
        INSERT INTO users (first_name,last_name,email,password_hash,role)
        VALUES (?,?,?,?, 'admin')
        """,
        ("System", "Admin", "admin@example.test", generate_password_hash("admin123")),
    )
    admin_id = admin_cursor.lastrowid
    student = UserRepository(connection).create_student(
        RegistrationInput("Ana", "Cruz", "+639171234567", "ana@example.test", "secret123"),
        generate_password_hash("secret123"),
    )
    section = CatalogRepository(connection).list_sections_for_course("CS201")[0]
    EnrollmentRepository(connection).add(student.id, section.id, "CS201")
    connection.commit()

    service = AdminService(
        connection,
        UserRepository(connection),
        EnrollmentRepository(connection),
        AdminRepository(connection),
    )

    assert service.delete_student(admin_id, student.id) is True
    assert UserRepository(connection).get_by_id(student.id) is None
    assert UserRepository(connection).get_by_id(admin_id).role == "admin"
    assert (
        connection.execute(
            "SELECT COUNT(*) FROM enrollments WHERE user_id=?", (student.id,)
        ).fetchone()[0]
        == 0
    )


def test_admin_service_rejects_non_admin(connection):
    student = UserRepository(connection).get_by_email("jamie@vatem.edu")
    service = AdminService(
        connection,
        UserRepository(connection),
        EnrollmentRepository(connection),
        AdminRepository(connection),
    )

    with pytest.raises(AuthorizationError):
        service.delete_student(student.id, student.id)


def test_admin_service_updates_student_inside_a_committed_transaction(connection):
    admin_cursor = connection.execute(
        """
        INSERT INTO users (first_name,last_name,email,password_hash,role)
        VALUES (?,?,?,?, 'admin')
        """,
        ("System", "Admin", "admin@example.test", generate_password_hash("admin123")),
    )
    admin_id = admin_cursor.lastrowid
    connection.commit()
    student = UserRepository(connection).get_by_email("jamie@vatem.edu")
    service = AdminService(
        connection,
        UserRepository(connection),
        EnrollmentRepository(connection),
        AdminRepository(connection),
    )

    updated = service.update_student(admin_id, student.id, {"address": "12 Mabini St"})

    assert updated.address == "12 Mabini St"
    assert connection.in_transaction is False


def test_admin_service_reports_duplicate_email_as_conflict(connection):
    admin_cursor = connection.execute(
        """
        INSERT INTO users (first_name,last_name,email,password_hash,role)
        VALUES (?,?,?,?, 'admin')
        """,
        ("System", "Admin", "admin@example.test", generate_password_hash("admin123")),
    )
    admin_id = admin_cursor.lastrowid
    connection.commit()
    student = UserRepository(connection).get_by_email("jamie@vatem.edu")
    service = AdminService(
        connection,
        UserRepository(connection),
        EnrollmentRepository(connection),
        AdminRepository(connection),
    )

    with pytest.raises(ConflictError, match="email already exists"):
        service.update_student(admin_id, student.id, {"email": "admin@example.test"})


def test_admin_service_creates_instructors_and_rejects_enrolled_student_conversion(connection):
    admin_cursor = connection.execute(
        """
        INSERT INTO users (first_name,last_name,email,password_hash,role)
        VALUES (?,?,?,?, 'admin')
        """,
        ("System", "Admin", "admin@example.test", generate_password_hash("admin123")),
    )
    admin_id = admin_cursor.lastrowid
    connection.commit()
    users = UserRepository(connection)
    enrollments = EnrollmentRepository(connection)
    service = AdminService(connection, users, enrollments, AdminRepository(connection))

    instructor = service.create_or_promote_instructor(
        "newinstructor@example.test", "long-instructor-password", "Taylor", "Reed"
    )

    assert instructor.role == "instructor"
    assert users.get_by_email("newinstructor@example.test").role == "instructor"
    service.assign_instructor(admin_id, 1, instructor.id)
    assert (
        connection.execute("SELECT instructor_id FROM sections WHERE id=1").fetchone()[0]
        == instructor.id
    )
    with pytest.raises(ConflictError, match="enrolled student"):
        service.create_or_promote_instructor(
            "jamie@vatem.edu", "long-instructor-password", "Jamie", "Morgan"
        )
