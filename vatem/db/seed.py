from __future__ import annotations

import sqlite3

from werkzeug.security import generate_password_hash

COURSES = [
    (
        "CS201",
        "Data structures & algorithms",
        3,
        "Build efficient solutions with lists, trees, and graphs.",
        "Computer science",
        2,
        "CS110",
        0,
        1,
    ),
    (
        "CS110",
        "Programming foundations",
        3,
        "Develop core programming skills through hands-on problem solving.",
        "Computer science",
        1,
        None,
        0,
        2,
    ),
    (
        "MATH120",
        "Linear algebra",
        3,
        "Explore vectors, matrices, and linear systems for computing.",
        "Mathematics",
        1,
        None,
        0,
        3,
    ),
    (
        "HUM210",
        "Ethics & technology",
        3,
        "Examine the ethical and social impact of technology.",
        "Humanities",
        2,
        None,
        1,
        4,
    ),
]

SECTIONS = [
    (
        "CS201",
        "A",
        "Tue,Thu",
        "09:00",
        "10:30",
        "Computing Hall 204",
        "Prof. Elena Park",
        30,
        12,
    ),
    (
        "CS201",
        "B",
        "Mon,Wed",
        "09:00",
        "10:30",
        "Computing Hall 208",
        "Prof. Daniel Cho",
        30,
        23,
    ),
    (
        "CS110",
        "A",
        "Mon,Wed",
        "09:00",
        "10:30",
        "Computing Hall 102",
        "Prof. Marcus Reed",
        30,
        20,
    ),
    (
        "MATH120",
        "A",
        "Tue,Thu",
        "11:00",
        "12:30",
        "Science Building 306",
        "Dr. Sofia Chen",
        30,
        20,
    ),
    (
        "HUM210",
        "A",
        "Mon,Wed",
        "14:00",
        "15:30",
        "Humanities Hall 118",
        "Dr. Olivia Brooks",
        30,
        10,
    ),
    (
        "HUM210",
        "B",
        "Tue,Thu",
        "14:00",
        "15:30",
        "Humanities Hall 120",
        "Dr. Olivia Brooks",
        30,
        8,
    ),
]


def seed_demo_data(connection: sqlite3.Connection, password: str) -> None:
    """Insert the development catalog and demo accounts without duplicating rows."""
    connection.executemany(
        """
        INSERT INTO courses (
            code, title, units, description, department, year_level,
            prerequisite, availability_pending, sort_order
        )
        VALUES (?,?,?,?,?,?,?,?,?)
        ON CONFLICT(code) DO NOTHING
        """,
        COURSES,
    )
    connection.executemany(
        """
        INSERT INTO sections (course_code,label,days,start,end,room,instructor,capacity,base_taken)
        VALUES (?,?,?,?,?,?,?,?,?)
        ON CONFLICT(course_code, label) DO NOTHING
        """,
        SECTIONS,
    )
    connection.execute(
        """
        INSERT INTO users (
            first_name, last_name, email, password_hash, role, student_id,
            program, year_level
        )
        VALUES (?,?,?,?,?,?,?,?)
        ON CONFLICT(email) DO UPDATE SET password_hash=excluded.password_hash
        """,
        (
            "Jamie",
            "Morgan",
            "jamie@vatem.edu",
            generate_password_hash(password),
            "student",
            "2026 01482",
            "BSc Computer Science",
            2,
        ),
    )
    user_id = connection.execute(
        "SELECT id FROM users WHERE email=?", ("jamie@vatem.edu",)
    ).fetchone()[0]
    instructor_email = "instructor@vatem.edu"
    instructor = connection.execute(
        "SELECT id, role FROM users WHERE email=?", (instructor_email,)
    ).fetchone()
    if instructor is None:
        connection.execute(
            """
            INSERT INTO users (first_name,last_name,email,password_hash,role)
            VALUES (?,?,?,?, 'instructor')
            """,
            ("Marcus", "Reed", instructor_email, generate_password_hash(password)),
        )
        instructor = connection.execute(
            "SELECT id, role FROM users WHERE email=?", (instructor_email,)
        ).fetchone()
    elif instructor[1] == "instructor":
        connection.execute(
            "UPDATE users SET password_hash=? WHERE id=?",
            (generate_password_hash(password), instructor[0]),
        )
    if instructor[1] == "instructor":
        connection.execute(
            "UPDATE sections SET instructor_id=? WHERE course_code='CS110'", (instructor[0],)
        )
    for code in ("CS110", "MATH120"):
        section_id = connection.execute(
            "SELECT id FROM sections WHERE course_code=? ORDER BY label LIMIT 1", (code,)
        ).fetchone()[0]
        connection.execute(
            """
            INSERT INTO enrollments (user_id,section_id,course_code)
            VALUES (?,?,?)
            ON CONFLICT(user_id, course_code) DO NOTHING
            """,
            (user_id, section_id, code),
        )
    connection.commit()
