from datetime import time

from vatem.domain.enrollment import evaluate_enrollment, sections_overlap
from vatem.domain.entities import Section


def make_section(**overrides):
    values = {
        "id": 1,
        "course_code": "CS201",
        "label": "A",
        "days": ("Mon",),
        "start": time(9, 0),
        "end": time(10, 0),
        "capacity": 30,
        "base_taken": 0,
        "live_taken": 0,
    }
    values.update(overrides)
    return Section(**values)


def test_adjacent_sections_do_not_overlap():
    earlier = make_section(start=time(9), end=time(10))
    later = make_section(id=2, start=time(10), end=time(11))

    assert sections_overlap(earlier, later) is False


def test_shared_time_and_day_is_a_conflict():
    candidate = make_section(start=time(9, 30), end=time(10, 30))
    enrolled = make_section(id=2, course_code="CS110")

    decision = evaluate_enrollment(candidate, [enrolled])

    assert decision.code == "schedule_conflict"
    assert decision.conflicting_course_code == "CS110"


def test_last_available_slot_is_allowed():
    candidate = make_section(capacity=30, base_taken=29)

    decision = evaluate_enrollment(candidate, [])

    assert decision.code == "allowed"
    assert candidate.available_slots == 1


def test_full_section_is_rejected():
    candidate = make_section(capacity=30, base_taken=29, live_taken=1)

    decision = evaluate_enrollment(candidate, [])

    assert decision.code == "full"
    assert candidate.available_slots == 0


def test_same_course_is_rejected_even_when_schedule_differs():
    candidate = make_section(course_code="CS201", start=time(15), end=time(16))
    enrolled = make_section(id=2, course_code="CS201")

    decision = evaluate_enrollment(candidate, [enrolled])

    assert decision.code == "duplicate_course"


def test_missing_or_empty_schedule_is_rejected():
    assert evaluate_enrollment(None, []).code == "missing"
    assert evaluate_enrollment(make_section(days=()), []).code == "missing"
