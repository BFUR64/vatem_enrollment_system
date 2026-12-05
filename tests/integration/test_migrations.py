import sqlite3
from pathlib import Path

import pytest

from vatem.db.connection import open_connection
from vatem.db.migrations import MigrationError, upgrade_database

MIGRATIONS = Path(__file__).resolve().parents[2] / "migrations"


def test_upgrade_from_empty_database_creates_schema(tmp_path):
    connection = open_connection(tmp_path / "fresh.db")

    applied = upgrade_database(connection, MIGRATIONS)

    assert applied == (
        "001_initial_schema.sql",
        "002_indexes_and_integrity.sql",
        "003_enrollment_consistency.sql",
        "004_role_separation.sql",
        "005_academic_requirements.sql",
    )
    tables = {
        row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")
    }
    assert {
        "schema_migrations", "users", "courses", "sections", "enrollments",
        "completed_courses",
    } <= tables
    assert connection.execute("PRAGMA foreign_keys").fetchone()[0] == 1
    columns = {row[1] for row in connection.execute("PRAGMA table_info(users)")}
    assert {"role", "email", "password_hash"} <= columns
    section_columns = {row[1] for row in connection.execute("PRAGMA table_info(sections)")}
    assert "instructor_id" in section_columns
    course_columns = {row[1] for row in connection.execute("PRAGMA table_info(courses)")}
    assert "eligible_programs" in course_columns
    indexes = {row[1] for row in connection.execute("PRAGMA index_list(enrollments)")}
    assert {"idx_enrollments_user_id", "idx_enrollments_course_code"} <= indexes
    section_indexes = {row[1] for row in connection.execute("PRAGMA index_list(sections)")}
    assert "idx_sections_instructor_id" in section_indexes
    connection.close()


def test_upgrade_legacy_database_preserves_data(tmp_path):
    database_path = tmp_path / "legacy.db"
    legacy = sqlite3.connect(database_path)
    legacy.executescript(
        """
        CREATE TABLE users (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          first_name TEXT NOT NULL, last_name TEXT NOT NULL,
          phone TEXT, email TEXT NOT NULL UNIQUE, password_hash TEXT NOT NULL,
          student_id TEXT, program TEXT, year_level INTEGER
        );
        CREATE TABLE courses (
          code TEXT PRIMARY KEY, title TEXT NOT NULL, units INTEGER NOT NULL,
          description TEXT, department TEXT, year_level INTEGER, prerequisite TEXT,
          availability_pending INTEGER DEFAULT 0, sort_order INTEGER
        );
        CREATE TABLE sections (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          course_code TEXT NOT NULL, label TEXT NOT NULL, days TEXT NOT NULL,
          start TEXT NOT NULL, end TEXT NOT NULL, room TEXT, instructor TEXT,
          capacity INTEGER NOT NULL, base_taken INTEGER NOT NULL
        );
        CREATE TABLE enrollments (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          user_id INTEGER NOT NULL, section_id INTEGER NOT NULL,
          course_code TEXT NOT NULL, UNIQUE (user_id, course_code)
        );
        INSERT INTO users (first_name,last_name,email,password_hash,student_id)
        VALUES ('Legacy','Student','legacy@example.test','hash','LEG-1');
        INSERT INTO courses (code,title,units) VALUES ('LEG100','Legacy Course',3);
        INSERT INTO sections (course_code,label,days,start,end,capacity,base_taken)
        VALUES ('LEG100','A','Mon','09:00','10:00',20,1);
        INSERT INTO enrollments (user_id,section_id,course_code)
        VALUES (1,1,'LEG100');
        """
    )
    legacy.commit()
    legacy.close()

    connection = open_connection(database_path)
    upgrade_database(connection, MIGRATIONS)

    user = connection.execute(
        "SELECT first_name, student_id, role FROM users WHERE email=?",
        ("legacy@example.test",),
    ).fetchone()
    assert tuple(user) == ("Legacy", "LEG-1", "student")
    assert connection.execute("SELECT COUNT(*) FROM enrollments").fetchone()[0] == 1
    connection.close()


def test_failed_migration_rolls_back_and_can_be_retried(tmp_path):
    migrations = tmp_path / "migrations"
    migrations.mkdir()
    (migrations / "001_base.sql").write_text("CREATE TABLE base (id INTEGER PRIMARY KEY);\n")
    broken = migrations / "002_partial.sql"
    broken.write_text("CREATE TABLE partial (id INTEGER PRIMARY KEY);\nNOT VALID SQL;\n")
    connection = open_connection(tmp_path / "retry.db")

    with pytest.raises(sqlite3.Error):
        upgrade_database(connection, migrations)

    assert connection.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name='partial'"
    ).fetchone() is None
    assert connection.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name='schema_migrations'"
    ).fetchone() is None

    broken.write_text("CREATE TABLE partial (id INTEGER PRIMARY KEY);\n")
    assert upgrade_database(connection, migrations) == ("001_base.sql", "002_partial.sql")
    assert connection.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name='partial'"
    ).fetchone()[0] == "partial"
    connection.close()


def test_upgrade_rejects_legacy_schema_without_required_uniqueness(tmp_path):
    database_path = tmp_path / "invalid-legacy.db"
    legacy_schema = (MIGRATIONS / "001_initial_schema.sql").read_text()
    legacy_schema = legacy_schema.replace("email TEXT NOT NULL UNIQUE", "email TEXT NOT NULL")
    legacy_schema = legacy_schema.replace(
        ",\n  UNIQUE (user_id, course_code)",
        "",
    )
    legacy = sqlite3.connect(database_path)
    legacy.executescript(legacy_schema)
    legacy.close()

    connection = open_connection(database_path)
    with pytest.raises(MigrationError, match="unique constraint"):
        upgrade_database(connection, MIGRATIONS)
    connection.close()
