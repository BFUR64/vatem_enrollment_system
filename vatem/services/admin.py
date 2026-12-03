from __future__ import annotations

import sqlite3

from werkzeug.security import generate_password_hash

from ..db.transactions import transaction
from ..domain.entities import User
from ..domain.validation import normalize_email
from ..repositories.admin import AdminRepository
from ..repositories.enrollments import EnrollmentRepository
from ..repositories.users import UserRepository
from .errors import AuthorizationError, ConflictError, NotFoundError


class AdminService:
    def __init__(
        self,
        connection,
        users: UserRepository,
        enrollments: EnrollmentRepository,
        admin_repository: AdminRepository,
    ) -> None:
        self.connection = connection
        self.users = users
        self.enrollments = enrollments
        self.admin_repository = admin_repository

    def _require_admin(self, admin_id: int) -> User:
        admin = self.users.get_by_id(admin_id)
        if admin is None or admin.role != "admin":
            raise AuthorizationError("administrator access required")
        return admin

    def update_student(self, admin_id: int, student_id: int, changes) -> User:
        self._require_admin(admin_id)
        student = self.users.get_by_id(student_id)
        if student is None or student.role != "student":
            raise NotFoundError("student not found")
        try:
            with transaction(self.connection):
                return self.users.update_fields(student_id, changes)
        except sqlite3.IntegrityError as error:
            if "UNIQUE" in str(error).upper():
                raise ConflictError("email already exists") from error
            raise

    def delete_student(self, admin_id: int, student_id: int) -> bool:
        self._require_admin(admin_id)
        student = self.users.get_by_id(student_id)
        if student is None or student.role != "student":
            raise NotFoundError("student not found")
        with transaction(self.connection):
            self.enrollments.delete_for_user(student_id)
            return self.users.delete_student(student_id)

    def delete_enrollment(self, admin_id: int, enrollment_id: int) -> bool:
        self._require_admin(admin_id)
        with transaction(self.connection):
            return self.admin_repository.delete_enrollment(enrollment_id)

    def create_or_promote_admin(
        self, email: str, password: str, first_name: str, last_name: str
    ) -> User:
        if len(password) < 12:
            raise ValueError("Use an admin password of at least 12 characters.")
        email = normalize_email(email)
        password_hash = generate_password_hash(password)
        with transaction(self.connection):
            existing = self.users.get_by_email(email)
            if existing is not None:
                return self.users.promote_admin(existing.id, password_hash)
            return self.users.create_admin(email, password_hash, first_name, last_name)

    def create_or_promote_instructor(
        self, email: str, password: str, first_name: str, last_name: str
    ) -> User:
        if len(password) < 12:
            raise ValueError("Use an instructor password of at least 12 characters.")
        email = normalize_email(email)
        password_hash = generate_password_hash(password)
        with transaction(self.connection):
            existing = self.users.get_by_email(email)
            if existing is None:
                return self.users.create_instructor(email, password_hash, first_name, last_name)
            if existing.role == "admin":
                raise ConflictError("an administrator account cannot become an instructor")
            if existing.role == "student" and self.enrollments.list_for_user(existing.id):
                raise ConflictError("an enrolled student cannot become an instructor")
            return self.users.promote_instructor(existing.id, password_hash)

    def assign_instructor(
        self, admin_id: int, section_id: int, instructor_id: int | None
    ) -> bool:
        self._require_admin(admin_id)
        if not self.admin_repository.section_exists(section_id):
            raise NotFoundError("section not found")
        if instructor_id is not None:
            instructor = self.users.get_by_id(instructor_id)
            if instructor is None or instructor.role != "instructor":
                raise NotFoundError("instructor not found")
        with transaction(self.connection):
            return self.admin_repository.assign_instructor(section_id, instructor_id)
