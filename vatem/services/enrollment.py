from __future__ import annotations

from dataclasses import dataclass

from ..db.transactions import transaction
from ..domain.enrollment import evaluate_enrollment
from ..repositories.protocols import CatalogReader, EnrollmentStore


@dataclass(frozen=True)
class EnrollmentResult:
    code: str
    course_code: str | None = None
    conflicting_course_code: str | None = None
    required_prerequisites: tuple[str, ...] = ()


class EnrollmentService:
    def __init__(
        self,
        connection,
        catalog: CatalogReader,
        enrollments: EnrollmentStore,
        users=None,
    ) -> None:
        self.connection = connection
        self.catalog = catalog
        self.enrollments = enrollments
        self.users = users

    def enroll(self, user_id: int, section_id: int) -> EnrollmentResult:
        with transaction(self.connection):
            candidate = self.catalog.get_section(section_id)
            enrolled = self.enrollments.list_for_user(user_id)
            decision = evaluate_enrollment(candidate, enrolled)
            if not decision.allowed:
                return EnrollmentResult(
                    code=decision.code,
                    course_code=candidate.course_code if candidate else None,
                    conflicting_course_code=decision.conflicting_course_code,
                )
            if self.users is not None:
                course = self.catalog.get_course(candidate.course_code)
                student = self.users.get_by_id(user_id)
                if course is None or student is None:
                    return EnrollmentResult(code="missing", course_code=candidate.course_code)

                completed_reader = getattr(self.enrollments, "list_completed_course_codes", None)
                completed = completed_reader(user_id) if completed_reader else set()
                required = tuple(
                    code.strip().upper()
                    for code in (course.prerequisite or "").replace(";", ",").split(",")
                    if code.strip()
                )
                missing = tuple(code for code in required if code not in completed)
                if missing:
                    return EnrollmentResult(
                        code="prerequisite_required",
                        course_code=candidate.course_code,
                        required_prerequisites=missing,
                    )

                if course.year_level is not None and (
                    student.year_level is None or student.year_level < course.year_level
                ):
                    return EnrollmentResult(
                        code="year_level_not_met", course_code=candidate.course_code
                    )

                eligible_programs = tuple(
                    name.strip().casefold()
                    for name in (course.eligible_programs or "").replace(";", ",").split(",")
                    if name.strip()
                )
                student_program = (student.program or "").strip().casefold()
                if eligible_programs and student_program not in eligible_programs:
                    return EnrollmentResult(
                        code="program_not_eligible", course_code=candidate.course_code
                    )
            self.enrollments.add(user_id, candidate.id, candidate.course_code)
            return EnrollmentResult(code="enrolled", course_code=candidate.course_code)

    def drop(self, user_id: int, course_code: str) -> bool:
        with transaction(self.connection):
            return self.enrollments.delete_by_course(user_id, course_code)
