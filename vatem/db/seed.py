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
        "CS100",
        0,
        1,
        "BS Computer Science, BS Information Technology",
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
        "BS Computer Science, BS Information Technology",
    ),
    (
        "MATH120",
        "Linear algebra",
        3,
        "Explore vectors, matrices, and linear systems for computing.",
        "Mathematics",
        1,
        "MATH100",
        0,
        3,
        None,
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
        None,
    ),
    (
        "CS100",
        "Introduction to computing",
        3,
        "Explore computing concepts, computer systems, and problem-solving fundamentals.",
        "Computer science",
        1,
        None,
        0,
        5,
        "BS Computer Science, BS Information Technology",
    ),
    (
        "MATH100",
        "College algebra",
        3,
        "Review algebraic expressions, equations, functions, and quantitative reasoning.",
        "Mathematics",
        1,
        None,
        0,
        6,
        None,
    ),
    (
        "ENG101",
        "Academic communication",
        3,
        "Develop reading, writing, and oral communication skills for academic work.",
        "General education",
        1,
        None,
        0,
        7,
        None,
    ),
    (
        "GE102",
        "Science, technology, and society",
        3,
        "Examine the relationship between scientific progress, technology, and society.",
        "General education",
        1,
        None,
        0,
        8,
        None,
    ),
    (
        "IT210",
        "Web development fundamentals",
        3,
        "Build client-side web pages and understand core web application concepts.",
        "Information technology",
        2,
        "CS100",
        0,
        9,
        "BS Information Technology",
    ),
    (
        "NET210",
        "Networking fundamentals",
        3,
        "Study network models, addressing, switching, routing, and basic configuration.",
        "Information technology",
        2,
        "CS100",
        0,
        10,
        "BS Information Technology, BS Computer Science",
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

    (
        "CS100", "A", "Mon,Wed", "08:00", "09:30", "Computing Hall 101",
        "Prof. Daniel Cho", 30, 8,
    ),
    (
        "CS100", "B", "Tue,Thu", "13:00", "14:30", "Computing Hall 105",
        "Prof. Elena Park", 30, 5,
    ),
    (
        "MATH100", "A", "Mon,Wed", "10:00", "11:30", "Science Building 201",
        "Dr. Sofia Chen", 35, 12,
    ),
    (
        "ENG101", "A", "Tue,Thu", "08:00", "09:30", "Humanities Hall 110",
        "Ms. Olivia Brooks", 35, 9,
    ),
    (
        "GE102", "A", "Fri", "09:00", "12:00", "Humanities Hall 112",
        "Dr. Olivia Brooks", 35, 15,
    ),
    (
        "IT210", "A", "Mon,Wed", "13:00", "14:30", "IT Laboratory 1",
        "Prof. Marcus Reed", 25, 6,
    ),
    (
        "NET210", "A", "Tue,Thu", "15:00", "16:30", "Networking Laboratory",
        "Prof. Elena Park", 25, 7,
    ),
]


def seed_demo_data(connection: sqlite3.Connection, password: str) -> None:
    """Insert the development catalog and demo accounts without duplicating rows."""
    connection.executemany(
        """
        INSERT INTO courses (
            code, title, units, description, department, year_level,
            prerequisite, availability_pending, sort_order, eligible_programs
        )
        VALUES (?,?,?,?,?,?,?,?,?,?)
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
        ON CONFLICT(email) DO UPDATE SET
            password_hash=excluded.password_hash,
            program=excluded.program,
            year_level=excluded.year_level
        """,
        (
            "Jamie",
            "Morgan",
            "jamie@vatem.edu",
            generate_password_hash(password),
            "student",
            "2026 01482",
            "BS Computer Science",
            2,
        ),
    )
    user_id = connection.execute(
        "SELECT id FROM users WHERE email=?", ("jamie@vatem.edu",)
    ).fetchone()[0]
    connection.executemany(
        """
        INSERT INTO completed_courses (user_id, course_code)
        VALUES (?,?) ON CONFLICT(user_id, course_code) DO NOTHING
        """,
        [(user_id, "CS100"), (user_id, "MATH100")],
    )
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
