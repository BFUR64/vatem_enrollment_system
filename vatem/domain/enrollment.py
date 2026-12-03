from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import time
from typing import Literal

from .entities import Section

DecisionCode = Literal[
    "allowed",
    "duplicate_course",
    "full",
    "missing",
    "schedule_conflict",
]


@dataclass(frozen=True)
class EnrollmentDecision:
    code: DecisionCode
    conflicting_course_code: str | None = None

    @property
    def allowed(self) -> bool:
        return self.code == "allowed"


def sections_overlap(left: Section, right: Section) -> bool:
    if not set(left.days) & set(right.days):
        return False
    return left.start < right.end and right.start < left.end


def evaluate_enrollment(
    candidate: Section | None, enrolled: Sequence[Section]
) -> EnrollmentDecision:
    if candidate is None or not candidate.days or candidate.start >= candidate.end:
        return EnrollmentDecision("missing")
    if any(section.course_code == candidate.course_code for section in enrolled):
        return EnrollmentDecision("duplicate_course")
    if candidate.available_slots <= 0:
        return EnrollmentDecision("full")
    for section in enrolled:
        if sections_overlap(candidate, section):
            return EnrollmentDecision("schedule_conflict", section.course_code)
    return EnrollmentDecision("allowed")


def parse_time(value: str) -> time:
    hour, minute = (int(part) for part in value.split(":", 1))
    return time(hour, minute)
