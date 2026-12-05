from __future__ import annotations

import sqlite3

from werkzeug.security import generate_password_hash

from ..domain.entities import User
from ..domain.validation import RegistrationInput, normalize_email

USER_FIELDS = (
    "id",
    "role",
    "first_name",
    "last_name",
    "email",
    "password_hash",
    "phone",
    "student_id",
    "program",
    "year_level",
    "address",
    "elementary",
    "secondary",
    "last_school",
    "hs_strand",
    "lrn",
    "civil_status",
    "gender",
    "dob",
    "pob",
    "nationality",
    "religion",
)


def user_from_row(row: sqlite3.Row) -> User:
    return User(**{field: row[field] for field in USER_FIELDS})


class UserRepository:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self.connection = connection

    def get_by_id(self, user_id: int) -> User | None:
        row = self.connection.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
        return user_from_row(row) if row else None

    def get_by_email(self, email: str) -> User | None:
        row = self.connection.execute(
            "SELECT * FROM users WHERE lower(email)=lower(?)", (normalize_email(email),)
        ).fetchone()
        return user_from_row(row) if row else None

    def create_student(self, input: RegistrationInput, password_hash: str) -> User:
        email = normalize_email(input.email)
        cursor = self.connection.execute(
            """
            INSERT INTO users (
                first_name,last_name,phone,email,password_hash,role,program,year_level,
                address,elementary,secondary,last_school,hs_strand,lrn,civil_status,
                gender,dob,pob,nationality,religion
            )
            VALUES (?,?,?,?,?,'student',?,?,?,?,?,?,?,?,?,?,?,?,?,?)
            """,
            (
                input.first_name.strip(), input.last_name.strip(), input.phone, email,
                password_hash, input.program, input.year_level, input.address,
                input.elementary, input.secondary, input.last_school, input.hs_strand,
                input.lrn, input.civil_status, input.gender, input.dob, input.pob,
                input.nationality, input.religion,
            ),
        )
        user_id = cursor.lastrowid
        self.connection.execute(
            "UPDATE users SET student_id=? WHERE id=?",
            (f"2026 {2000 + user_id:05d}", user_id),
        )
        user = self.get_by_id(user_id)
        assert user is not None
        return user

    def create_student_with_password(self, input: RegistrationInput) -> User:
        return self.create_student(input, generate_password_hash(input.password))

    def update_fields(self, user_id: int, changes) -> User:
        allowed = {
            "first_name",
            "last_name",
            "phone",
            "email",
            "student_id",
            "program",
            "year_level",
            "address",
            "elementary",
            "secondary",
            "last_school",
            "hs_strand",
            "lrn",
            "civil_status",
            "gender",
            "dob",
            "pob",
            "nationality",
            "religion",
        }
        unknown = set(changes) - allowed
        if unknown:
            raise ValueError(f"unsupported user fields: {', '.join(sorted(unknown))}")
        normalized = dict(changes)
        for required_field in ("first_name", "last_name", "email"):
            if required_field in normalized and not str(normalized[required_field] or "").strip():
                raise ValueError(f"{required_field.replace('_', ' ').capitalize()} is required.")
        if "email" in normalized and normalized["email"] is not None:
            normalized["email"] = normalize_email(str(normalized["email"]))
        if normalized:
            columns = ", ".join(f"{column}=?" for column in normalized)
            self.connection.execute(
                f"UPDATE users SET {columns} WHERE id=?",
                (*normalized.values(), user_id),
            )
        user = self.get_by_id(user_id)
        if user is None:
            raise ValueError("user not found")
        return user

    def delete_student(self, user_id: int) -> bool:
        cursor = self.connection.execute(
            "DELETE FROM users WHERE id=? AND role='student'", (user_id,)
        )
        return cursor.rowcount > 0

    def delete_instructor(self, user_id: int) -> bool:
        cursor = self.connection.execute(
            "DELETE FROM users WHERE id=? AND role='instructor'", (user_id,)
        )
        return cursor.rowcount > 0

    def create_admin(self, email: str, password_hash: str, first_name: str, last_name: str) -> User:
        cursor = self.connection.execute(
            """
            INSERT INTO users (first_name,last_name,email,password_hash,role)
            VALUES (?,?,?,?,'admin')
            """,
            (first_name.strip(), last_name.strip(), normalize_email(email), password_hash),
        )
        user = self.get_by_id(cursor.lastrowid)
        assert user is not None
        return user

    def create_instructor(
        self, email: str, password_hash: str, first_name: str, last_name: str
    ) -> User:
        cursor = self.connection.execute(
            """
            INSERT INTO users (first_name,last_name,email,password_hash,role)
            VALUES (?,?,?,?,'instructor')
            """,
            (first_name.strip(), last_name.strip(), normalize_email(email), password_hash),
        )
        user = self.get_by_id(cursor.lastrowid)
        assert user is not None
        return user

    def promote_admin(self, user_id: int, password_hash: str) -> User:
        self.connection.execute(
            "UPDATE users SET role='admin', password_hash=? WHERE id=?",
            (password_hash, user_id),
        )
        user = self.get_by_id(user_id)
        if user is None:
            raise ValueError("user not found")
        return user

    def promote_instructor(self, user_id: int, password_hash: str) -> User:
        self.connection.execute(
            "UPDATE users SET role='instructor', password_hash=? WHERE id=?",
            (password_hash, user_id),
        )
        user = self.get_by_id(user_id)
        if user is None:
            raise ValueError("user not found")
        return user
