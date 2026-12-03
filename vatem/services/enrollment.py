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


class EnrollmentService:
    def __init__(
        self,
        connection,
        catalog: CatalogReader,
        enrollments: EnrollmentStore,
    ) -> None:
        self.connection = connection
        self.catalog = catalog
        self.enrollments = enrollments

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
            self.enrollments.add(user_id, candidate.id, candidate.course_code)
            return EnrollmentResult(code="enrolled", course_code=candidate.course_code)

    def drop(self, user_id: int, course_code: str) -> bool:
        with transaction(self.connection):
            return self.enrollments.delete_by_course(user_id, course_code)
