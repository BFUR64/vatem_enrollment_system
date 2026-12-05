from __future__ import annotations

import sqlite3

from ..domain.entities import Enrollment, User
from .catalog import SECTION_QUERY, section_from_row
from .users import user_from_row


class EnrollmentRepository:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self.connection = connection

    def list_for_user(self, user_id: int):
        rows = self.connection.execute(
            SECTION_QUERY.replace(
                "{where}", "JOIN enrollments en ON en.section_id = s.id WHERE en.user_id=?"
            ),
            (user_id,),
        ).fetchall()
        return [section_from_row(row) for row in rows]

    def add(self, user_id: int, section_id: int, course_code: str) -> Enrollment:
        cursor = self.connection.execute(
            "INSERT INTO enrollments (user_id,section_id,course_code) VALUES (?,?,?)",
            (user_id, section_id, course_code),
        )
        return Enrollment(cursor.lastrowid, user_id, section_id, course_code)

    def delete_by_course(self, user_id: int, course_code: str) -> bool:
        cursor = self.connection.execute(
            "DELETE FROM enrollments WHERE user_id=? AND course_code=?",
            (user_id, course_code),
        )
        return cursor.rowcount > 0

    def delete_for_user(self, user_id: int) -> int:
        cursor = self.connection.execute("DELETE FROM enrollments WHERE user_id=?", (user_id,))
        return cursor.rowcount

    def list_completed_course_codes(self, user_id: int) -> set[str]:
        rows = self.connection.execute(
            "SELECT course_code FROM completed_courses WHERE user_id=?", (user_id,)
        ).fetchall()
        return {row[0] for row in rows}

    def list_students_for_section(self, section_id: int) -> list[User]:
        rows = self.connection.execute(
            """
            SELECT u.*
            FROM enrollments e
            JOIN users u ON u.id=e.user_id
            WHERE e.section_id=?
            ORDER BY u.last_name, u.first_name
            """,
            (section_id,),
        ).fetchall()
        return [user_from_row(row) for row in rows]

    def count_students_for_section(self, section_id: int) -> int:
        return int(
            self.connection.execute(
                "SELECT COUNT(*) FROM enrollments WHERE section_id=?", (section_id,)
            ).fetchone()[0]
        )

    def list_roster_students_for_section(self, section_id: int) -> list[sqlite3.Row]:
        """Return only the student details needed by an instructor's class roster."""
        return self.connection.execute(
            """
            SELECT u.id, u.first_name, u.last_name, u.student_id, u.program
            FROM enrollments e
            JOIN users u ON u.id=e.user_id
            WHERE e.section_id=?
            ORDER BY u.last_name, u.first_name
            """,
            (section_id,),
        ).fetchall()
