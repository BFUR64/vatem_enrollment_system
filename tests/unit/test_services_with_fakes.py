from datetime import time

import pytest
from werkzeug.security import check_password_hash, generate_password_hash

from vatem.domain.entities import Course, Section, User
from vatem.domain.validation import RegistrationInput
from vatem.services.auth import AuthService
from vatem.services.catalog import CatalogService
from vatem.services.errors import ValidationServiceError


def make_user(password: str = "secret123"):
    return User(
        id=1,
        role="student",
        first_name="Jamie",
        last_name="Morgan",
        email="jamie@example.test",
        password_hash=generate_password_hash(password),
    )


class FakeUsers:
    def __init__(self, user=None):
        self.user = user
        self.created = None

    def get_by_email(self, email):
        return self.user if self.user and self.user.email == email.lower() else None

    def create_student(self, input, password_hash):
        self.created = (input, password_hash)
        self.user = User(
            id=2,
            role="student",
            first_name=input.first_name,
            last_name=input.last_name,
            email=input.email,
            password_hash=password_hash,
        )
        return self.user


class FakeCatalog:
    def list_courses(self):
        return [Course("CS201", "Data structures", 3, department="Computer science")]

    def list_sections_for_course(self, course_code):
        return [
            Section(
                id=10,
                course_code=course_code,
                label="A",
                days=("Tue",),
                start=time(9),
                end=time(10),
                capacity=30,
                base_taken=1,
                live_taken=0,
            )
        ]


class FakeEnrollments:
    def list_for_user(self, user_id):
        return []


class CalendarEnrollments(FakeEnrollments):
    def list_for_user(self, user_id):
        return [
            Section(
                id=10,
                course_code="CS201",
                label="A",
                days=("Mon", "Wed"),
                start=time(9),
                end=time(10),
                capacity=30,
                base_taken=1,
                live_taken=0,
                room="Room 101",
            )
        ]


def test_auth_service_authenticates_valid_password():
    service = AuthService(FakeUsers(make_user()))

    user = service.authenticate("JAMIE@EXAMPLE.TEST", "secret123")

    assert user is not None
    assert user.id == 1


def test_auth_service_registers_valid_student_with_hashed_password():
    users = FakeUsers()
    service = AuthService(users)
    input = RegistrationInput("Ana", "Cruz", "+639171234567", "Ana@Example.Test", "secret123")

    user = service.register_student(input)

    assert user.email == "ana@example.test"
    assert check_password_hash(users.created[1], "secret123")


def test_auth_service_rejects_invalid_registration():
    service = AuthService(FakeUsers())

    with pytest.raises(ValidationServiceError) as error:
        service.register_student(RegistrationInput("", "", "555", "bad", "short"))

    assert {"first_name", "last_name", "phone", "email", "password"} <= error.value.errors.keys()


def test_catalog_service_marks_enrolled_course():
    service = CatalogService(FakeCatalog(), FakeEnrollments())

    catalog = service.catalog_for(1)

    assert catalog[0].course.code == "CS201"
    assert catalog[0].enrolled is False
    assert catalog[0].sections[0].available_slots == 29


def test_catalog_service_builds_interactive_calendar_events():
    service = CatalogService(FakeCatalog(), CalendarEnrollments())

    calendar = service.calendar_for(1)

    assert calendar.enrolled_count == 1
    assert calendar.events_by_day["Mon"][0].course_code == "CS201"
    assert calendar.events_by_day["Mon"][0].start_label == "9:00 AM"
    assert calendar.events_by_day["Mon"][0].top == 56
    assert calendar.events_by_day["Wed"][0].section_id == 10
    assert calendar.events_by_day["Tue"] == ()
