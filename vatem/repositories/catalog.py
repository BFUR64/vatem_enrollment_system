from __future__ import annotations

import sqlite3

from ..domain.enrollment import parse_time
from ..domain.entities import Course, Section


def course_from_row(row: sqlite3.Row) -> Course:
    return Course(
        code=row["code"],
        title=row["title"],
        units=row["units"],
        description=row["description"],
        department=row["department"],
        year_level=row["year_level"],
        prerequisite=row["prerequisite"],
        availability_pending=bool(row["availability_pending"]),
        sort_order=row["sort_order"],
        eligible_programs=row["eligible_programs"],
    )


def section_from_row(row: sqlite3.Row) -> Section:
    return Section(
        id=row["id"],
        course_code=row["course_code"],
        label=row["label"],
        days=tuple(day.strip() for day in row["days"].split(",") if day.strip()),
        start=parse_time(row["start"]),
        end=parse_time(row["end"]),
        capacity=row["capacity"],
        base_taken=row["base_taken"],
        live_taken=row["live_taken"],
        room=row["room"],
        instructor=row["instructor"],
        instructor_id=row["instructor_id"],
    )


SECTION_QUERY = """
    SELECT s.*, COUNT(e.id) AS live_taken
    FROM sections s
    LEFT JOIN enrollments e ON e.section_id = s.id
    {where}
    GROUP BY s.id
    ORDER BY s.label
"""


class CatalogRepository:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self.connection = connection

    def list_courses(self) -> list[Course]:
        rows = self.connection.execute("SELECT * FROM courses ORDER BY sort_order, code").fetchall()
        return [course_from_row(row) for row in rows]

    def get_course(self, course_code: str) -> Course | None:
        row = self.connection.execute("SELECT * FROM courses WHERE code=?", (course_code,)).fetchone()
        return course_from_row(row) if row else None

    def get_section(self, section_id: int) -> Section | None:
        row = self.connection.execute(
            SECTION_QUERY.format(where="WHERE s.id=?"), (section_id,)
        ).fetchone()
        return section_from_row(row) if row else None

    def list_sections_for_course(self, course_code: str) -> list[Section]:
        rows = self.connection.execute(
            SECTION_QUERY.format(where="WHERE s.course_code=?"), (course_code,)
        ).fetchall()
        return [section_from_row(row) for row in rows]

    def list_sections_for_instructor(self, instructor_id: int) -> list[Section]:
        rows = self.connection.execute(
            SECTION_QUERY.format(where="WHERE s.instructor_id=?"), (instructor_id,)
        ).fetchall()
        return [section_from_row(row) for row in rows]
