from __future__ import annotations

from dataclasses import dataclass

from ..domain.entities import Course, Section, User
from ..repositories.protocols import CatalogReader, EnrollmentStore
from .errors import NotFoundError


@dataclass(frozen=True)
class TeachingSection:
    course: Course
    section: Section
    roster_count: int


class InstructorService:
    def __init__(self, catalog: CatalogReader, enrollments: EnrollmentStore) -> None:
        self.catalog = catalog
        self.enrollments = enrollments

    def sections_for(self, instructor_id: int) -> list[TeachingSection]:
        courses = {course.code: course for course in self.catalog.list_courses()}
        teaching = []
        for section in self.catalog.list_sections_for_instructor(instructor_id):
            course = courses.get(section.course_code)
            if course is None:
                continue
            teaching.append(
                TeachingSection(
                    course=course,
                    section=section,
                    roster_count=self.enrollments.count_students_for_section(section.id),
                )
            )
        return teaching

    def section_with_roster(
        self, instructor_id: int, section_id: int
    ) -> tuple[TeachingSection, list[User]]:
        assignment = next(
            (
                teaching
                for teaching in self.sections_for(instructor_id)
                if teaching.section.id == section_id
            ),
            None,
        )
        if assignment is None:
            raise NotFoundError("teaching section not found")
        return assignment, self.enrollments.list_roster_students_for_section(section_id)
