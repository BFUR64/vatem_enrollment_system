from __future__ import annotations

from dataclasses import dataclass
from datetime import time

from ..domain.entities import Course, Section
from ..repositories.protocols import CatalogReader, EnrollmentStore


@dataclass(frozen=True)
class CatalogCourse:
    course: Course
    sections: tuple[Section, ...]
    enrolled: bool


CALENDAR_DAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
CALENDAR_DAY_LABELS = {
    "Mon": "Monday",
    "Tue": "Tuesday",
    "Wed": "Wednesday",
    "Thu": "Thursday",
    "Fri": "Friday",
    "Sat": "Saturday",
    "Sun": "Sunday",
}
CALENDAR_START_HOUR = 8
CALENDAR_END_HOUR = 18
CALENDAR_SLOT_HEIGHT = 56


@dataclass(frozen=True)
class CalendarEvent:
    course_code: str
    course_title: str
    section_id: int
    section_label: str
    start_label: str
    end_label: str
    room: str | None
    instructor: str | None
    top: int
    height: int


@dataclass(frozen=True)
class CalendarSchedule:
    days: tuple[str, ...]
    day_labels: dict[str, str]
    hour_labels: tuple[str, ...]
    events_by_day: dict[str, tuple[CalendarEvent, ...]]
    enrolled_count: int


class CatalogService:
    def __init__(self, catalog: CatalogReader, enrollments: EnrollmentStore) -> None:
        self.catalog = catalog
        self.enrollments = enrollments

    def catalog_for(self, user_id: int) -> list[CatalogCourse]:
        enrolled_codes = {
            section.course_code for section in self.enrollments.list_for_user(user_id)
        }
        return [
            CatalogCourse(
                course=course,
                sections=tuple(self.catalog.list_sections_for_course(course.code)),
                enrolled=course.code in enrolled_codes,
            )
            for course in self.catalog.list_courses()
        ]

    def calendar_for(self, user_id: int) -> CalendarSchedule:
        courses = {course.code: course for course in self.catalog.list_courses()}
        sections = self.enrollments.list_for_user(user_id)
        events_by_day: dict[str, list[CalendarEvent]] = {day: [] for day in CALENDAR_DAYS}

        for section in sections:
            course = courses.get(section.course_code)
            if course is None:
                continue
            for raw_day in section.days:
                day = _calendar_day(raw_day)
                if day is None:
                    continue
                events_by_day[day].append(_calendar_event(course, section))

        return CalendarSchedule(
            days=CALENDAR_DAYS,
            day_labels=CALENDAR_DAY_LABELS,
            hour_labels=tuple(
                _format_time(time(hour))
                for hour in range(CALENDAR_START_HOUR, CALENDAR_END_HOUR + 1)
            ),
            events_by_day={
                day: tuple(sorted(events, key=lambda event: event.top))
                for day, events in events_by_day.items()
            },
            enrolled_count=len(sections),
        )


def _calendar_day(value: str) -> str | None:
    candidate = value.strip().lower()[:3]
    return next((day for day in CALENDAR_DAYS if day.lower() == candidate), None)


def _format_time(value: time) -> str:
    hour = value.hour % 12 or 12
    meridiem = "AM" if value.hour < 12 else "PM"
    return f"{hour}:{value.minute:02d} {meridiem}"


def _calendar_event(course: Course, section: Section) -> CalendarEvent:
    start_minutes = section.start.hour * 60 + section.start.minute
    end_minutes = section.end.hour * 60 + section.end.minute
    calendar_start = CALENDAR_START_HOUR * 60
    top = max(0, (start_minutes - calendar_start) * CALENDAR_SLOT_HEIGHT // 60)
    duration = max(end_minutes - start_minutes, 30)
    height = max(72, duration * CALENDAR_SLOT_HEIGHT // 60)
    return CalendarEvent(
        course_code=course.code,
        course_title=course.title,
        section_id=section.id,
        section_label=section.label,
        start_label=_format_time(section.start),
        end_label=_format_time(section.end),
        room=section.room,
        instructor=section.instructor,
        top=top,
        height=height,
    )
