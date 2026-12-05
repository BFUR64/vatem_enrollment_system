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

    def course_exists(self, code: str) -> bool:
        return self.connection.execute(
            "SELECT 1 FROM courses WHERE code=?", (code,)
        ).fetchone() is not None

    def get_course(self, code: str):
        return self.connection.execute("SELECT * FROM courses WHERE code=?", (code,)).fetchone()

    def create_course(self, values: dict) -> None:
        self.connection.execute(
            """
            INSERT INTO courses (
                code,title,units,description,department,year_level,prerequisite,
                availability_pending,sort_order,eligible_programs
            ) VALUES (?,?,?,?,?,?,?,0,?,?)
            """,
            (
                values["code"], values["title"], values["units"], values["description"],
                values["department"], values["year_level"], values["prerequisite"],
                values["sort_order"], values["eligible_programs"],
            ),
        )

    def update_course(self, code: str, values: dict) -> bool:
        cursor = self.connection.execute(
            """
            UPDATE courses
            SET title=?, units=?, description=?, department=?, year_level=?,
                prerequisite=?, eligible_programs=?
            WHERE code=?
            """,
            (
                values["title"], values["units"], values["description"],
                values["department"], values["year_level"], values["prerequisite"],
                values["eligible_programs"], code,
            ),
        )
        return cursor.rowcount > 0

    def course_has_enrollments(self, code: str) -> bool:
        return self.connection.execute(
            "SELECT 1 FROM enrollments WHERE course_code=? LIMIT 1", (code,)
        ).fetchone() is not None

    def delete_course_and_sections(self, code: str) -> bool:
        self.connection.execute("DELETE FROM sections WHERE course_code=?", (code,))
        cursor = self.connection.execute("DELETE FROM courses WHERE code=?", (code,))
        return cursor.rowcount > 0

    def create_section(self, course_code: str, values: dict) -> int:
        cursor = self.connection.execute(
            """
            INSERT INTO sections (
                course_code,label,days,start,end,room,instructor,instructor_id,capacity,base_taken
            ) VALUES (?,?,?,?,?,?,?,?,?,0)
            """,
            (
                course_code, values["label"], values["days"], values["start"],
                values["end"], values["room"], values["instructor"],
                values["instructor_id"], values["capacity"],
            ),
        )
        return int(cursor.lastrowid)

    def get_section(self, section_id: int):
        return self.connection.execute(
            """
            SELECT s.*, COUNT(e.id) AS live_taken,
                   u.first_name AS instructor_first_name,
                   u.last_name AS instructor_last_name
            FROM sections s
            LEFT JOIN users u ON u.id=s.instructor_id AND u.role='instructor'
            LEFT JOIN enrollments e ON e.section_id=s.id
            WHERE s.id=?
            GROUP BY s.id
            """,
            (section_id,),
        ).fetchone()

    def update_section(self, section_id: int, values: dict) -> bool:
        cursor = self.connection.execute(
            """
            UPDATE sections
            SET label=?, days=?, start=?, end=?, room=?, instructor=?,
                instructor_id=?, capacity=?
            WHERE id=?
            """,
            (
                values["label"], values["days"], values["start"], values["end"],
                values["room"], values["instructor"], values["instructor_id"],
                values["capacity"], section_id,
            ),
        )
        return cursor.rowcount > 0

    def section_has_enrollments(self, section_id: int) -> bool:
        return self.connection.execute(
            "SELECT 1 FROM enrollments WHERE section_id=? LIMIT 1", (section_id,)
        ).fetchone() is not None

    def delete_section(self, section_id: int) -> bool:
        cursor = self.connection.execute("DELETE FROM sections WHERE id=?", (section_id,))
        return cursor.rowcount > 0

    def completed_course_codes(self, student_id: int) -> list[str]:
        rows = self.connection.execute(
            "SELECT course_code FROM completed_courses WHERE user_id=? ORDER BY course_code",
            (student_id,),
        ).fetchall()
        return [row[0] for row in rows]

    def set_completed_courses(
        self, student_id: int, course_codes: list[str], admin_id: int
    ) -> None:
        unique_codes = sorted(set(course_codes))
        if unique_codes:
            placeholders = ",".join("?" for _ in unique_codes)
            existing = {
                row[0]
                for row in self.connection.execute(
                    f"SELECT code FROM courses WHERE code IN ({placeholders})", unique_codes
                ).fetchall()
            }
            unknown = set(unique_codes) - existing
            if unknown:
                raise ValueError(f"Unknown course codes: {', '.join(sorted(unknown))}")
        self.connection.execute("DELETE FROM completed_courses WHERE user_id=?", (student_id,))
        self.connection.executemany(
            """
            INSERT INTO completed_courses (user_id, course_code, completed_by)
            VALUES (?,?,?)
            """,
            [(student_id, code, admin_id) for code in unique_codes],
        )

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
                   s.instructor, s.instructor_id, s.capacity, s.base_taken,
                   COUNT(e.id) AS live_taken,
                   u.first_name AS instructor_first_name,
                   u.last_name AS instructor_last_name
            FROM sections s
            LEFT JOIN users u ON u.id=s.instructor_id AND u.role='instructor'
            LEFT JOIN enrollments e ON e.section_id=s.id
            GROUP BY s.id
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

    def find_instructor_schedule_conflict(
        self,
        instructor_id: int,
        days: str,
        start: str,
        end: str,
        exclude_section_id: int | None = None,
    ):
        """Return an already-assigned section that overlaps the proposed schedule, if any."""
        rows = self.connection.execute(
            """
            SELECT id, course_code, label, days, start, end
            FROM sections
            WHERE instructor_id=? AND (? IS NULL OR id<>?)
            ORDER BY id
            """,
            (instructor_id, exclude_section_id, exclude_section_id),
        ).fetchall()
        proposed_days = {part.strip()[:3].title() for part in str(days).split(",") if part.strip()}
        for row in rows:
            existing_days = {
                part.strip()[:3].title()
                for part in str(row["days"]).split(",")
                if part.strip()
            }
            overlaps_time = str(start) < str(row["end"]) and str(row["start"]) < str(end)
            if proposed_days.intersection(existing_days) and overlaps_time:
                return row
        return None

    def instructor_has_sections(self, instructor_id: int) -> bool:
        return self.connection.execute(
            "SELECT 1 FROM sections WHERE instructor_id=? LIMIT 1", (instructor_id,)
        ).fetchone() is not None

    def table_overview(self):
        table_names = ("users", "courses", "sections", "enrollments", "completed_courses")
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
