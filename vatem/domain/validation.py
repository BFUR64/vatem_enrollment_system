from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class RegistrationInput:
    first_name: str
    last_name: str
    phone: str
    email: str
    password: str


@dataclass(frozen=True)
class ValidationResult:
    normalized: RegistrationInput
    errors: dict[str, str]

    @property
    def is_valid(self) -> bool:
        return not self.errors


def normalize_email(value: str) -> str:
    return value.strip().lower()


def validate_registration(input: RegistrationInput) -> ValidationResult:
    phone = re.sub(r"[\s\-()]", "", input.phone.strip())
    normalized = RegistrationInput(
        first_name=input.first_name.strip(),
        last_name=input.last_name.strip(),
        phone=phone,
        email=normalize_email(input.email),
        password=input.password,
    )
    errors: dict[str, str] = {}
    if not normalized.first_name:
        errors["first_name"] = "Required"
    if not normalized.last_name:
        errors["last_name"] = "Required"
    if not re.fullmatch(r"\+\d{6,15}", normalized.phone):
        errors["phone"] = "Include your country code, e.g. +1"
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", normalized.email):
        errors["email"] = "Enter a valid email address"
    if len(normalized.password) < 8 or not re.search(r"\d", normalized.password):
        errors["password"] = "Use 8 or more characters, including a number."
    return ValidationResult(normalized=normalized, errors=errors)
