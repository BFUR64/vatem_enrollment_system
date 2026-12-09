from __future__ import annotations

import re
from dataclasses import dataclass
from .programs import YEAR_LEVEL_OPTIONS

@dataclass(frozen=True)
class RegistrationInput:
    first_name: str
    last_name: str
    phone: str
    email: str
    password: str
    program: str | None = None
    year_level: int | None = None
    address: str | None = None
    elementary: str | None = None
    secondary: str | None = None
    last_school: str | None = None
    hs_strand: str | None = None
    lrn: str | None = None
    civil_status: str | None = None
    gender: str | None = None
    dob: str | None = None
    pob: str | None = None
    nationality: str | None = None
    religion: str | None = None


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
        program=(input.program or "").strip() or None,
        year_level=input.year_level,
        address=(input.address or "").strip() or None,
        elementary=(input.elementary or "").strip() or None,
        secondary=(input.secondary or "").strip() or None,
        last_school=(input.last_school or "").strip() or None,
        hs_strand=(input.hs_strand or "").strip() or None,
        lrn=(input.lrn or "").strip() or None,
        civil_status=(input.civil_status or "").strip() or None,
        gender=(input.gender or "").strip() or None,
        dob=(input.dob or "").strip() or None,
        pob=(input.pob or "").strip() or None,
        nationality=(input.nationality or "").strip() or None,
        religion=(input.religion or "").strip() or None,
    )
    errors: dict[str, str] = {}
    if not normalized.first_name:
        errors["first_name"] = "Required"
    if not normalized.last_name:
        errors["last_name"] = "Required"
    if not re.fullmatch(r"\+\d{6,15}", normalized.phone):
        errors["phone"] = "Enter a valid phone number with country code, e.g. +639171234567."
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", normalized.email):
        errors["email"] = "Enter a valid email address"
    if len(normalized.password) < 8 or not re.search(r"\d", normalized.password):
        errors["password"] = "Use 8 or more characters, including a number."
    if input.year_level is not None and input.year_level not in YEAR_LEVEL_OPTIONS:
        errors["year_level"] = "Choose a valid year level."
    return ValidationResult(normalized=normalized, errors=errors)
