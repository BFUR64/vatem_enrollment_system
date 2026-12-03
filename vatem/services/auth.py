from __future__ import annotations

from werkzeug.security import check_password_hash, generate_password_hash

from ..db.transactions import transaction
from ..domain.entities import User
from ..domain.validation import RegistrationInput, validate_registration
from ..repositories.protocols import UserReader
from .errors import ConflictError, ValidationServiceError


class AuthService:
    def __init__(self, users: UserReader, connection=None) -> None:
        self.users = users
        self.connection = connection

    def register_student(self, input: RegistrationInput) -> User:
        result = validate_registration(input)
        if not result.is_valid:
            raise ValidationServiceError(result.errors)
        if self.connection is None:
            if self.users.get_by_email(result.normalized.email) is not None:
                raise ConflictError("email already exists")
            return self.users.create_student(
                result.normalized,
                generate_password_hash(result.normalized.password),
            )
        with transaction(self.connection):
            if self.users.get_by_email(result.normalized.email) is not None:
                raise ConflictError("email already exists")
            return self.users.create_student(
                result.normalized,
                generate_password_hash(result.normalized.password),
            )

    def authenticate(self, email: str, password: str) -> User | None:
        user = self.users.get_by_email(email)
        if user is None or not check_password_hash(user.password_hash, password):
            return None
        return user
