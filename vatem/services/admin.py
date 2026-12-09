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
from ..domain.programs import PROGRAM_OPTIONS, YEAR_LEVEL_OPTIONS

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

    def _ensure_instructor_schedule_available(
        self, instructor_id: int | None, section_values: dict, exclude_section_id: int | None = None
    ) -> None:
        if instructor_id is None:
            return
        conflict = self.admin_repository.find_instructor_schedule_conflict(
            instructor_id=instructor_id,
            days=section_values["days"],
            start=section_values["start"],
            end=section_values["end"],
            exclude_section_id=exclude_section_id,
        )
        if conflict is not None:
            raise ConflictError(
                f"Instructor already has a schedule during {conflict['days']} "
                f"{conflict['start']}–{conflict['end']} for "
                f"{conflict['course_code']} Section {conflict['label']}."
            )

    def update_student(
        self,
        admin_id: int,
        student_id: int,
        changes,
        completed_course_codes: list[str] | None = None,
    ) -> User:
        """Update a student record after validating any supplied fields."""
        self._require_admin(admin_id)
        student = self.users.get_by_id(student_id)
        if student is None or student.role != "student":
            raise NotFoundError("student not found")

        changes = dict(changes)

        if "program" in changes:
            program = str(changes.get("program") or "").strip()
            if program not in PROGRAM_OPTIONS:
                raise ValueError("Please select a valid academic program.")
            changes["program"] = program

        if "year_level" in changes:
            raw_year = changes.get("year_level")
            if raw_year in (None, ""):
                changes["year_level"] = None
            else:
                try:
                    year_level = int(raw_year)
                except (TypeError, ValueError) as error:
                    raise ValueError("Year level must be a number from 1 to 6.") from error
                if year_level not in YEAR_LEVEL_OPTIONS:
                    raise ValueError("Year level must be between 1 and 6.")
                changes["year_level"] = year_level

        if "email" in changes:
            email = normalize_email(str(changes.get("email") or ""))
            if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
                raise ValueError("Please enter a valid email address.")
            changes["email"] = email

        if "phone" in changes:
            raw_phone = str(changes.get("phone") or "").strip()
            if not raw_phone:
                changes["phone"] = None
            else:
                phone = re.sub(r"[\s\-()]", "", raw_phone)
                if not re.fullmatch(r"\+\d{6,15}", phone):
                    raise ValueError(
                        "Enter a valid phone number with country code, "
                        "e.g. +639171234567."
                    )
                changes["phone"] = phone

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

    def create_instructor_account(
        self,
        admin_id: int,
        email: str,
        password: str,
        first_name: str,
        last_name: str,
    ) -> User:
        """Create a new instructor without silently changing an existing user's role."""
        self._require_admin(admin_id)
        first_name = first_name.strip()
        last_name = last_name.strip()
        email = normalize_email(email)
        if not first_name or not last_name:
            raise ValueError("Instructor first and last names are required.")
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
            raise ValueError("Please enter a valid instructor email address.")
        if len(password) < 12:
            raise ValueError("Use an instructor password of at least 12 characters.")
        if self.users.get_by_email(email) is not None:
            raise ConflictError("An account with that email already exists.")
        password_hash = generate_password_hash(password)
        try:
            with transaction(self.connection):
                return self.users.create_instructor(
                    email, password_hash, first_name, last_name
                )
        except sqlite3.IntegrityError as error:
            if "UNIQUE" in str(error).upper():
                raise ConflictError("An account with that email already exists.") from error
            raise

    def update_instructor(
        self, admin_id: int, instructor_id: int, changes: dict
    ) -> User:
        self._require_admin(admin_id)
        instructor = self.users.get_by_id(instructor_id)
        if instructor is None or instructor.role != "instructor":
            raise NotFoundError("instructor not found")

        allowed = {"first_name", "last_name", "email"}
        changes = {key: value for key, value in dict(changes).items() if key in allowed}
        for field in ("first_name", "last_name"):
            value = str(changes.get(field, getattr(instructor, field)) or "").strip()
            if not value:
                raise ValueError(f"Instructor {field.replace('_', ' ')} is required.")
            changes[field] = value

        email = normalize_email(str(changes.get("email", instructor.email) or ""))
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
            raise ValueError("Please enter a valid instructor email address.")
        existing = self.users.get_by_email(email)
        if existing is not None and existing.id != instructor_id:
            raise ConflictError("An account with that email already exists.")
        changes["email"] = email
        try:
            with transaction(self.connection):
                return self.users.update_fields(instructor_id, changes)
        except sqlite3.IntegrityError as error:
            if "UNIQUE" in str(error).upper():
                raise ConflictError("An account with that email already exists.") from error
            raise

    def delete_instructor(self, admin_id: int, instructor_id: int) -> bool:
        self._require_admin(admin_id)
        instructor = self.users.get_by_id(instructor_id)
        if instructor is None or instructor.role != "instructor":
            raise NotFoundError("instructor not found")
        if self.admin_repository.instructor_has_sections(instructor_id):
            raise ConflictError(
                "This instructor is assigned to one or more sections. "
                "Reassign those sections before deleting the account."
            )
        with transaction(self.connection):
            return self.users.delete_instructor(instructor_id)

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
        self._ensure_instructor_schedule_available(section["instructor_id"], section)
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
        self._ensure_instructor_schedule_available(
            section["instructor_id"], section, exclude_section_id=section_id
        )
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
        section = self.admin_repository.get_section(section_id)
        if section is None:
            raise NotFoundError("section not found")
        if instructor_id is not None:
            instructor = self.users.get_by_id(instructor_id)
            if instructor is None or instructor.role != "instructor":
                raise NotFoundError("instructor not found")
        self._ensure_instructor_schedule_available(
            instructor_id,
            {"days": section["days"], "start": section["start"], "end": section["end"]},
            exclude_section_id=section_id,
        )
        with transaction(self.connection):
            return self.admin_repository.assign_instructor(section_id, instructor_id)
