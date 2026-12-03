from __future__ import annotations

import sqlite3
from datetime import UTC, datetime
from pathlib import Path


class MigrationError(RuntimeError):
    """Raised when a database cannot be safely upgraded."""


LEGACY_REQUIRED_COLUMNS = {
    "users": {
        "id": "INTEGER",
        "first_name": "TEXT",
        "last_name": "TEXT",
        "email": "TEXT",
        "password_hash": "TEXT",
        "role": "TEXT NOT NULL DEFAULT 'student'",
        "phone": "TEXT",
        "student_id": "TEXT",
        "program": "TEXT",
        "year_level": "INTEGER",
        "address": "TEXT",
        "elementary": "TEXT",
        "secondary": "TEXT",
        "last_school": "TEXT",
        "hs_strand": "TEXT",
        "lrn": "TEXT",
        "civil_status": "TEXT",
        "gender": "TEXT",
        "dob": "TEXT",
        "pob": "TEXT",
        "nationality": "TEXT",
        "religion": "TEXT",
    },
    "courses": {"code": "TEXT", "title": "TEXT", "units": "INTEGER"},
    "sections": {
        "id": "INTEGER",
        "course_code": "TEXT",
        "label": "TEXT",
        "days": "TEXT",
        "start": "TEXT",
        "end": "TEXT",
        "capacity": "INTEGER",
        "base_taken": "INTEGER",
    },
    "enrollments": {
        "id": "INTEGER",
        "user_id": "INTEGER",
        "section_id": "INTEGER",
        "course_code": "TEXT",
    },
}


def _migration_names(migrations_path: Path) -> list[str]:
    return sorted(path.name for path in migrations_path.glob("*.sql"))


def _ensure_ledger(connection: sqlite3.Connection) -> None:
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS schema_migrations (
            name TEXT PRIMARY KEY,
            applied_at TEXT NOT NULL
        )
        """
    )


def _table_names(connection: sqlite3.Connection) -> set[str]:
    return {
        row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")
    }


def _column_names(connection: sqlite3.Connection, table: str) -> set[str]:
    return {row[1] for row in connection.execute(f"PRAGMA table_info({table})")}


def _has_unique_constraint(
    connection: sqlite3.Connection, table: str, columns: tuple[str, ...]
) -> bool:
    for index in connection.execute(f"PRAGMA index_list({table})"):
        if not index[2]:
            continue
        index_columns = tuple(
            row[2] for row in connection.execute(f"PRAGMA index_info({index[1]})")
        )
        if index_columns == columns:
            return True
    return False


def _record_migration(connection: sqlite3.Connection, name: str) -> None:
    connection.execute(
        "INSERT INTO schema_migrations (name, applied_at) VALUES (?, ?)",
        (name, datetime.now(UTC).isoformat()),
    )


def _execute_script_atomically(connection: sqlite3.Connection, sql: str) -> None:
    statement: list[str] = []
    for line in sql.splitlines(keepends=True):
        statement.append(line)
        candidate = "".join(statement)
        if sqlite3.complete_statement(candidate):
            if candidate.strip():
                connection.execute(candidate)
            statement.clear()
    remainder = "".join(statement).strip()
    if remainder:
        connection.execute(remainder)


def _baseline_legacy_database(connection: sqlite3.Connection, first_migration: str) -> None:
    tables = _table_names(connection) - {"schema_migrations"}
    expected_tables = set(LEGACY_REQUIRED_COLUMNS)
    if not tables:
        return
    if not expected_tables <= tables:
        missing = ", ".join(sorted(expected_tables - tables))
        raise MigrationError(f"unsupported legacy schema; missing tables: {missing}")
    for table, columns in {
        "users": ("email",),
        "enrollments": ("user_id", "course_code"),
    }.items():
        if not _has_unique_constraint(connection, table, columns):
            joined_columns = ", ".join(columns)
            raise MigrationError(
                "unsupported legacy schema; missing unique constraint on "
                f"{table} ({joined_columns})"
            )

    for table, required_columns in LEGACY_REQUIRED_COLUMNS.items():
        existing = _column_names(connection, table)
        missing = set(required_columns) - existing
        if table == "users":
            for column in sorted(missing):
                connection.execute(
                    f"ALTER TABLE users ADD COLUMN {column} {required_columns[column]}"
                )
        elif missing:
            missing_columns = ", ".join(sorted(missing))
            raise MigrationError(
                f"unsupported legacy schema; missing columns in {table}: {missing_columns}"
            )

    _record_migration(connection, first_migration)


def upgrade_database(connection: sqlite3.Connection, migrations_path: Path) -> tuple[str, ...]:
    """Apply ordered migrations, preserving the known legacy schema."""
    migrations_path = Path(migrations_path)
    names = _migration_names(migrations_path)
    if not names:
        raise MigrationError(f"no migration files found in {migrations_path}")

    with connection:
        connection.execute("BEGIN IMMEDIATE")
        _ensure_ledger(connection)
        applied = {row[0] for row in connection.execute("SELECT name FROM schema_migrations")}
        if not applied:
            _baseline_legacy_database(connection, names[0])
            applied = {row[0] for row in connection.execute("SELECT name FROM schema_migrations")}

        applied_now: list[str] = []
        for name in names:
            if name in applied:
                continue
            sql = (migrations_path / name).read_text(encoding="utf-8")
            _execute_script_atomically(connection, sql)
            _record_migration(connection, name)
            applied_now.append(name)
        return tuple(applied_now)
