from __future__ import annotations

import re
import sqlite3
from datetime import time

from werkzeug.security import generate_password_hash

from ..db.transactions import transaction
from ..domain.entities import User
from ..domain.validation import normalize_email
from ..repositories.admin import AdminRepository
from ..repositories.enrollments import EnrollmentRepository
from ..repositories.users import UserRepository
from .errors import AuthorizationError, ConflictError, NotFoundError
from ..domain.programs import PROGRAM_OPTIONS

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

    def update_student(
        self, admin_id: int, student_id: int, changes,
        completed_course_codes: list[str] | None = None,
    ) -> User:
        self._require_admin(admin_id)
        student = self.users.get_by_id(student_id)
        if student is None or student.role != "student":
            raise NotFoundError("student not found")
        try:
            with transaction(self.connection):
                updated = self.users.update_fields(student_id, changes)
                if completed_course_codes is not None:
                    self.admin_repository.set_completed_courses(
                        student_id, completed_course_codes, admin_id
                    )
                return updated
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


   
    @staticmethod
    def _course_values(values, code: str | None = None) -> dict:
        course_code = (code or str(values.get("code", ""))).strip().upper()

        if not re.fullmatch(r"[A-Z0-9_-]{2,20}", course_code):
            raise ValueError(
                "Enter a course code using 2–20 letters, numbers, hyphens, or underscores."
            )

        title = str(values.get("title", "")).strip()

        if not title:
            raise ValueError("Course title is required.")

        try:
            units = int(values.get("units", 0))
        except (TypeError, ValueError) as error:
            raise ValueError("Units must be a whole number.") from error

        if not 1 <= units <= 10:
            raise ValueError("Units must be between 1 and 10.")

        year_raw = str(values.get("year_level", "")).strip()

        try:
            year_level = int(year_raw) if year_raw else None
        except ValueError as error:
            raise ValueError("Choose a valid year level.") from error

        if year_level is not None and not 1 <= year_level <= 6:
            raise ValueError("Year level must be between 1 and 6.")

        prerequisites = str(values.get("prerequisite", "")).strip().upper()

        prerequisite_codes = [
            item.strip()
            for item in re.split(r"[,;]", prerequisites)
            if item.strip()
        ]

        if course_code in prerequisite_codes:
            raise ValueError("A course cannot be its own prerequisite.")

        # Get selected programs from admin checkboxes
        if hasattr(values, "getlist"):
            raw_programs = values.getlist("eligible_programs")
        else:
            raw_programs = values.get("eligible_programs", "")

        if isinstance(raw_programs, str):
            raw_programs = re.split(r"[,;]", raw_programs)

        program_names = list(dict.fromkeys(
            str(item).strip()
            for item in raw_programs
            if str(item).strip()
        ))

        from ..domain.programs import PROGRAM_OPTIONS

        invalid_programs = [
            program for program in program_names
            if program not in PROGRAM_OPTIONS
        ]

        if invalid_programs:
            raise ValueError(
                "Select eligible programs from the available list."
            )

        # IMPORTANT: Return the course dictionary
        return {
            "code": course_code,
            "title": title,
            "units": units,
            "description": str(values.get("description", "")).strip() or None,
            "department": str(values.get("department", "")).strip() or None,
            "year_level": year_level,
            "prerequisite": ",".join(prerequisite_codes) or None,
            "eligible_programs": ", ".join(program_names) or None,
        }

    def create_course(self, admin_id: int, values: dict) -> str:
        self._require_admin(admin_id)
        course = self._course_values(values)
        if self.admin_repository.course_exists(course["code"]):
            raise ConflictError("a course with that code already exists")
        for prerequisite in (course["prerequisite"] or "").split(","):
            if prerequisite and not self.admin_repository.course_exists(prerequisite):
                raise ValueError(f"Prerequisite course {prerequisite} does not exist.")
        try:
            with transaction(self.connection):
                course["sort_order"] = self.connection.execute(
                    "SELECT COALESCE(MAX(sort_order), 0) + 1 FROM courses"
                ).fetchone()[0]
                self.admin_repository.create_course(course)
        except sqlite3.IntegrityError as error:
            if "UNIQUE" in str(error).upper() or "PRIMARY KEY" in str(error).upper():
                raise ConflictError("a course with that code already exists") from error
            raise
        return course["code"]

    def update_course(self, admin_id: int, code: str, values: dict) -> bool:
        self._require_admin(admin_id)

        if not self.admin_repository.course_exists(code):
            raise NotFoundError("course not found")

        course = self._course_values(values, code=code)

        for prerequisite in (course["prerequisite"] or "").split(","):
            if prerequisite and not self.admin_repository.course_exists(prerequisite):
                raise ValueError(
                    f"Prerequisite course {prerequisite} does not exist."
                )

        with transaction(self.connection):
            return self.admin_repository.update_course(code, course)
        
    def delete_course(self, admin_id: int, code: str) -> bool:
        self._require_admin(admin_id)
        if not self.admin_repository.course_exists(code):
            raise NotFoundError("course not found")
        if self.admin_repository.course_has_enrollments(code):
            raise ConflictError("This course has active enrollments. Remove those enrollments first.")
        for other_course in self.admin_repository.list_courses():
            if other_course["code"] == code:
                continue
            prerequisites = {
                item.strip().upper()
                for item in (other_course["prerequisite"] or "").replace(";", ",").split(",")
                if item.strip()
            }
            if code.upper() in prerequisites:
                raise ConflictError(
                    f"{code} is a prerequisite for {other_course['code']}; update that course first."
                )
        with transaction(self.connection):
            return self.admin_repository.delete_course_and_sections(code)

    @staticmethod
    def _section_values(values: dict, get_user=None) -> dict:
        label = str(values.get("label", "")).strip().upper()
        if not label or len(label) > 20:
            raise ValueError("Enter a section label of 1–20 characters.")
        allowed_days = {"mon": "Mon", "tue": "Tue", "wed": "Wed", "thu": "Thu",
                        "fri": "Fri", "sat": "Sat", "sun": "Sun"}
        days = []
        for raw_day in re.split(r"[,;]", str(values.get("days", ""))):
            day = raw_day.strip().lower()[:3]
            if day and day not in allowed_days:
                raise ValueError("Use day names such as Mon, Tue, and Wed.")
            if day and allowed_days[day] not in days:
                days.append(allowed_days[day])
        if not days:
            raise ValueError("Select at least one class day.")
        try:
            start = time.fromisoformat(str(values.get("start", ""))).strftime("%H:%M")
            end_time = time.fromisoformat(str(values.get("end", "")))
            end = end_time.strftime("%H:%M")
            start_time = time.fromisoformat(start)
        except ValueError as error:
            raise ValueError("Enter valid start and end times in 24-hour format.") from error
        if start_time >= end_time:
            raise ValueError("The section end time must be later than the start time.")
        try:
            capacity = int(values.get("capacity", 0))
        except (TypeError, ValueError) as error:
            raise ValueError("Capacity must be a whole number.") from error
        if not 1 <= capacity <= 500:
            raise ValueError("Capacity must be between 1 and 500.")
        instructor_id = values.get("instructor_id")
        if instructor_id in (None, ""):
            instructor_id = None
            instructor_name = None
        else:
            try:
                instructor_id = int(instructor_id)
            except (TypeError, ValueError) as error:
                raise ValueError("Select a valid instructor.") from error
            assigned_instructor = get_user(instructor_id) if get_user is not None else None
            if assigned_instructor is None or assigned_instructor.role != "instructor":
                raise ValueError("Select a valid instructor.")
            instructor_name = (
                f"{assigned_instructor.first_name} {assigned_instructor.last_name}"
            )
        return {
            "label": label,
            "days": ",".join(days),
            "start": start,
            "end": end,
            "room": str(values.get("room", "")).strip() or None,
            "instructor_id": instructor_id,
            "instructor": instructor_name,
            "capacity": capacity,
        }

    def create_section(self, admin_id: int, course_code: str, values: dict) -> int:
        self._require_admin(admin_id)
        if not self.admin_repository.course_exists(course_code):
            raise NotFoundError("course not found")
        section = self._section_values(values, self.users.get_by_id)
        try:
            with transaction(self.connection):
                return self.admin_repository.create_section(course_code, section)
        except sqlite3.IntegrityError as error:
            if "UNIQUE" in str(error).upper():
                raise ConflictError("that section label already exists for this course") from error
            raise

    def update_section(self, admin_id: int, section_id: int, values: dict) -> bool:
        self._require_admin(admin_id)
        current = self.admin_repository.get_section(section_id)
        if current is None:
            raise NotFoundError("section not found")
        section = self._section_values(values, self.users.get_by_id)
        if section["capacity"] < current["base_taken"] + current["live_taken"]:
            raise ValueError("Capacity cannot be lower than the number of students already assigned.")
        try:
            with transaction(self.connection):
                return self.admin_repository.update_section(section_id, section)
        except sqlite3.IntegrityError as error:
            if "UNIQUE" in str(error).upper():
                raise ConflictError("that section label already exists for this course") from error
            raise

    def delete_section(self, admin_id: int, section_id: int) -> bool:
        self._require_admin(admin_id)
        if self.admin_repository.get_section(section_id) is None:
            raise NotFoundError("section not found")
        if self.admin_repository.section_has_enrollments(section_id):
            raise ConflictError("This section has enrolled students. Remove its enrollments first.")
        with transaction(self.connection):
            return self.admin_repository.delete_section(section_id)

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
