from __future__ import annotations

from dataclasses import dataclass
from datetime import time


@dataclass(frozen=True)
class User:
    id: int
    role: str
    first_name: str
    last_name: str
    email: str
    password_hash: str
    phone: str | None = None
    student_id: str | None = None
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
class Course:
    code: str
    title: str
    units: int
    description: str | None = None
    department: str | None = None
    year_level: int | None = None
    prerequisite: str | None = None
    availability_pending: bool = False
    sort_order: int | None = None
    eligible_programs: str | None = None


@dataclass(frozen=True)
class Section:
    id: int
    course_code: str
    label: str
    days: tuple[str, ...]
    start: time
    end: time
    capacity: int
    base_taken: int
    live_taken: int
    room: str | None = None
    instructor: str | None = None
    instructor_id: int | None = None

    @property
    def taken(self) -> int:
        return self.base_taken + self.live_taken

    @property
    def available_slots(self) -> int:
        return max(self.capacity - self.taken, 0)


@dataclass(frozen=True)
class Enrollment:
    id: int
    user_id: int
    section_id: int
    course_code: str
