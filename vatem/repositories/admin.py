from __future__ import annotations

import sqlite3

from .users import user_from_row


class AdminRepository:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self.connection = connection

    def list_students(self, search: str) -> list:
        pattern = f"%{search.strip().lower()}%"
        rows = self.connection.execute(
            """
            SELECT * FROM users
            WHERE role='student'
              AND (lower(first_name) LIKE ? OR lower(last_name) LIKE ?
                   OR lower(email) LIKE ? OR lower(coalesce(student_id, '')) LIKE ?)
            ORDER BY last_name, first_name
            """,
            (pattern, pattern, pattern, pattern),
        ).fetchall()
        return [user_from_row(row) for row in rows]

    def delete_enrollment(self, enrollment_id: int) -> bool:
        cursor = self.connection.execute("DELETE FROM enrollments WHERE id=?", (enrollment_id,))
        return cursor.rowcount > 0

    def stats(self) -> dict[str, int]:
        return {
            "students": self.connection.execute(
                "SELECT COUNT(*) FROM users WHERE role='student'"
            ).fetchone()[0],
            "instructors": self.connection.execute(
                "SELECT COUNT(*) FROM users WHERE role='instructor'"
            ).fetchone()[0],
            "courses": self.connection.execute("SELECT COUNT(*) FROM courses").fetchone()[0],
            "sections": self.connection.execute("SELECT COUNT(*) FROM sections").fetchone()[0],
            "enrollments": self.connection.execute("SELECT COUNT(*) FROM enrollments").fetchone()[
                0
            ],
        }

    def list_enrollments(self):
        return self.connection.execute(
            """
            SELECT e.id, u.student_id, u.first_name, u.last_name, c.code, c.title,
                   s.label, s.days, s.start, s.end, s.instructor, s.room
            FROM enrollments e
            JOIN users u ON u.id=e.user_id
            JOIN sections s ON s.id=e.section_id
            JOIN courses c ON c.code=e.course_code
            ORDER BY u.last_name, c.code
            """
        ).fetchall()

    def list_courses(self):
        return self.connection.execute(
            """
            SELECT c.*, COUNT(DISTINCT s.id) AS section_count,
                   COUNT(DISTINCT e.id) AS enrollment_count
            FROM courses c
            LEFT JOIN sections s ON s.course_code=c.code
            LEFT JOIN enrollments e ON e.course_code=c.code
            GROUP BY c.code
            ORDER BY c.sort_order, c.code
            """
        ).fetchall()

    def list_courses_with_sections(self):
        courses = self.list_courses()
        sections = self.connection.execute(
            """
            SELECT s.id, s.course_code, s.label, s.days, s.start, s.end, s.room,
                   s.instructor, s.instructor_id,
                   u.first_name AS instructor_first_name,
                   u.last_name AS instructor_last_name
            FROM sections s
            LEFT JOIN users u ON u.id=s.instructor_id AND u.role='instructor'
            ORDER BY s.course_code, s.label
            """
        ).fetchall()
        sections_by_course: dict[str, list] = {}
        for section in sections:
            sections_by_course.setdefault(section["course_code"], []).append(section)
        return [
            {"course": course, "sections": sections_by_course.get(course["code"], [])}
            for course in courses
        ]

    def list_instructors(self):
        return self.connection.execute(
            """
            SELECT u.*, COUNT(s.id) AS assigned_section_count
            FROM users u
            LEFT JOIN sections s ON s.instructor_id=u.id
            WHERE u.role='instructor'
            GROUP BY u.id
            ORDER BY u.last_name, u.first_name
            """
        ).fetchall()

    def section_exists(self, section_id: int) -> bool:
        return (
            self.connection.execute("SELECT 1 FROM sections WHERE id=?", (section_id,)).fetchone()
            is not None
        )

    def assign_instructor(self, section_id: int, instructor_id: int | None) -> bool:
        cursor = self.connection.execute(
            "UPDATE sections SET instructor_id=? WHERE id=?", (instructor_id, section_id)
        )
        return cursor.rowcount > 0

    def table_overview(self):
        table_names = ("users", "courses", "sections", "enrollments")
        return [
            {
                "name": name,
                "count": self.connection.execute(f"SELECT COUNT(*) FROM {name}").fetchone()[0],
                "columns": [
                    row[1] for row in self.connection.execute(f"PRAGMA table_info({name})")
                ],
            }
            for name in table_names
        ]
