from __future__ import annotations

from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from ..repositories.catalog import CatalogRepository
from ..repositories.enrollments import EnrollmentRepository
from ..repositories.users import UserRepository
from ..services.catalog import CatalogService
from ..services.enrollment import EnrollmentService
from ..services.profile import ProfileChanges, ProfileService
from .auth_helpers import student_required
from .database import get_db

student_bp = Blueprint("student", __name__)


def _repositories():
    connection = get_db()
    return (
        connection,
        UserRepository(connection),
        CatalogRepository(connection),
        EnrollmentRepository(connection),
    )


@student_bp.get("/")
def index():
    if g.get("current_user") is None:
        return redirect(url_for("auth.login"))
    destinations = {
        "admin": "admin.dashboard",
        "instructor": "instructor.dashboard",
        "student": "student.dashboard",
    }
    return redirect(url_for(destinations.get(g.current_user.role, "student.dashboard")))


@student_bp.get("/dashboard")
@student_required
def dashboard():
    _, _, catalog, enrollments = _repositories()
    items = CatalogService(catalog, enrollments).catalog_for(g.current_user.id)
    return render_template("dashboard.html", catalog=items)


@student_bp.get("/courses")
@student_required
def courses():
    _, _, catalog, enrollments = _repositories()
    items = CatalogService(catalog, enrollments).catalog_for(g.current_user.id)
    return render_template("courses.html", courses=items)


@student_bp.get("/courses/<code>")
@student_required
def course_detail(code):
    _, _, catalog, enrollments = _repositories()
    course = next(
        (
            item
            for item in CatalogService(catalog, enrollments).catalog_for(g.current_user.id)
            if item.course.code == code
        ),
        None,
    )
    if course is None:
        abort(404)
    selected_id = request.args.get("section", type=int)
    chosen = next((section for section in course.sections if section.id == selected_id), None)
    return render_template("course_detail.html", item=course, chosen=chosen)


@student_bp.post("/courses/<code>/enroll")
@student_required
def enroll(code):
    connection, _, catalog, enrollments = _repositories()
    section_id = request.form.get("section_id", type=int)
    candidate = catalog.get_section(section_id) if section_id else None
    if candidate is None or candidate.course_code != code:
        flash("Choose a valid section first.", "warn")
        return redirect(url_for("student.course_detail", code=code))
    result = EnrollmentService(
        connection, catalog, enrollments, UserRepository(connection)
    ).enroll(g.current_user.id, section_id)
    if result.code == "enrolled":
        flash(f"You are now enrolled in {code}.", "ok")
        return redirect(url_for("student.calendar"))
    message = {
        "duplicate_course": f"You are already enrolled in {code}.",
        "full": "This section is full.",
        "schedule_conflict": f"This section conflicts with {result.conflicting_course_code}.",
        "prerequisite_required": (
            "Complete the prerequisite course(s) first: "
            + ", ".join(result.required_prerequisites)
            + "."
        ),
        "year_level_not_met": "Your year level does not meet the requirement for this course.",
        "program_not_eligible": "Your academic program is not eligible for this course.",
        "missing": "That section no longer exists.",
    }.get(result.code, "Enrollment could not be completed.")
    flash(message, "warn")
    return redirect(url_for("student.course_detail", code=code, section=section_id))


def _render_calendar():
    _, _, catalog, enrollments = _repositories()
    schedule = CatalogService(catalog, enrollments).calendar_for(g.current_user.id)
    return render_template("calendar.html", calendar=schedule)


@student_bp.get("/calendar")
@student_required
def calendar():
    return _render_calendar()


@student_bp.get("/enrolled")
@student_required
def enrolled():
    return _render_calendar()


@student_bp.post("/enrolled/<code>/drop")
@student_required
def drop(code):
    connection, _, _, enrollments = _repositories()
    EnrollmentService(
        connection, CatalogRepository(connection), enrollments, UserRepository(connection)
    ).drop(g.current_user.id, code)
    flash(f"{code} was dropped from your enrollment.", "ok")
    return redirect(url_for("student.calendar"))


@student_bp.route("/profile", methods=["GET", "POST"])
@student_required
def profile():
    if request.method == "POST":
        profile_fields = (
            "first_name", "last_name", "address", "email", "phone", "elementary",
            "secondary", "last_school", "hs_strand", "lrn", "civil_status", "gender",
            "dob", "pob", "nationality", "religion",
        )
        changes = {
            key: request.form.get(key, "").strip() or None
            for key in profile_fields
            if key in request.form
        }
        try:
            connection = get_db()
            ProfileService(UserRepository(connection), connection).update(
                g.current_user.id, ProfileChanges(changes)
            )
        except ValueError as error:
            flash(str(error), "warn")
            return redirect(url_for("student.profile"))
        except Exception as error:
            if "UNIQUE" in str(error).upper():
                flash("That email is already used by another account.", "warn")
                return redirect(url_for("student.profile"))
            raise
        flash("Profile updated.", "ok")
        return redirect(url_for("student.profile"))
    return render_template("profile.html", profile=g.current_user)
