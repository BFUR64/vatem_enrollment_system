from __future__ import annotations

from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from ..repositories.admin import AdminRepository
from ..repositories.enrollments import EnrollmentRepository
from ..repositories.users import UserRepository
from ..services.admin import AdminService
from ..services.errors import ConflictError, NotFoundError
from .auth_helpers import admin_required
from .database import get_db
from ..domain.programs import PROGRAM_OPTIONS, YEAR_LEVEL_OPTIONS
admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


def _service():
    connection = get_db()
    users = UserRepository(connection)
    enrollments = EnrollmentRepository(connection)
    return (
        connection,
        users,
        enrollments,
        AdminService(connection, users, enrollments, AdminRepository(connection)),
    )


def _course_form_context(course=None, form_data=None):
    if form_data is not None:
        selected_programs = form_data.getlist("eligible_programs")
    elif course is not None and course["eligible_programs"]:
        selected_programs = [
            item.strip() for item in course["eligible_programs"].split(",") if item.strip()
        ]
    else:
        selected_programs = []
    return {
        "course": course,
        "program_options": PROGRAM_OPTIONS,
        "form_data": form_data,
        "selected_programs": selected_programs,
        "year_level_options": YEAR_LEVEL_OPTIONS,
    }


def _section_form_context(course, section=None, form_data=None):
    return {
        "course": course,
        "section": section,
        "instructors": AdminRepository(get_db()).list_instructors(),
        "form_data": form_data,
    }


@admin_bp.get("")
@admin_required
def dashboard():
    repository = AdminRepository(get_db())
    return render_template("admin/dashboard.html", stats=repository.stats())


@admin_bp.get("/students")
@admin_required
def students():
    rows = AdminRepository(get_db()).list_students(request.args.get("q", ""))
    return render_template("admin/students.html", students=rows, q=request.args.get("q", ""))


@admin_bp.route("/instructors", methods=["GET", "POST"])
@admin_required
def instructors():
    repository = AdminRepository(get_db())
    if request.method == "POST":
        form = request.form
        try:
            _service()[3].create_instructor_account(
                g.current_user.id,
                form.get("email", ""),
                form.get("password", ""),
                form.get("first_name", ""),
                form.get("last_name", ""),
            )
        except (ValueError, ConflictError) as error:
            flash(str(error), "warn")
            return render_template(
                "admin/instructors.html",
                instructors=repository.list_instructors(),
                form_data=form,
            )
        flash("Instructor account created successfully.", "ok")
        return redirect(url_for("admin.instructors"))
    return render_template(
        "admin/instructors.html", instructors=repository.list_instructors(), form_data=None
    )


@admin_bp.route("/instructors/<int:instructor_id>/edit", methods=["GET", "POST"])
@admin_required
def edit_instructor(instructor_id: int):
    _, users, _, service = _service()
    instructor = users.get_by_id(instructor_id)
    if instructor is None or instructor.role != "instructor":
        abort(404)
    if request.method == "POST":
        changes = {
            "first_name": request.form.get("first_name", "").strip(),
            "last_name": request.form.get("last_name", "").strip(),
            "email": request.form.get("email", "").strip(),
        }
        try:
            service.update_instructor(g.current_user.id, instructor_id, changes)
        except (ValueError, ConflictError) as error:
            flash(str(error), "warn")
            return render_template(
                "admin/instructor_edit.html", instructor=instructor, form_data=request.form
            )
        flash("Instructor account updated.", "ok")
        return redirect(url_for("admin.instructors"))
    return render_template(
        "admin/instructor_edit.html", instructor=instructor, form_data=None
    )


@admin_bp.post("/instructors/<int:instructor_id>/delete")
@admin_required
def delete_instructor(instructor_id: int):
    try:
        _service()[3].delete_instructor(g.current_user.id, instructor_id)
    except NotFoundError:
        abort(404)
    except ConflictError as error:
        flash(str(error), "warn")
    else:
        flash("Instructor account deleted.", "ok")
    return redirect(url_for("admin.instructors"))


@admin_bp.route("/students/<int:student_id>/edit", methods=["GET", "POST"])
@admin_required
def edit_student(student_id):
    _, users, _, service = _service()
    student = users.get_by_id(student_id)
    if student is None or student.role != "student":
        abort(404)
    if request.method == "POST":
        changes = {
            key: request.form.get(key, "").strip() or None
            for key in (
                "first_name", "last_name", "email", "phone", "program", "address",
                "elementary", "secondary", "last_school", "hs_strand", "lrn",
                "civil_status", "gender", "dob", "pob", "nationality", "religion",
            )
        }
        year_value = request.form.get("year_level", "").strip()
        try:
            changes["year_level"] = int(year_value) if year_value else None
            service.update_student(
                g.current_user.id,
                student_id,
                changes,
                request.form.getlist("completed_course_codes"),
            )
        except ConflictError:
            flash("That email is already used by another account.", "warn")
            repository = AdminRepository(get_db())
            return render_template(
                "admin/student_edit.html",
                student=student,
                courses=repository.list_courses(),
                completed_course_codes=request.form.getlist("completed_course_codes"),
                program_options=PROGRAM_OPTIONS,
                form_data=request.form,
                year_level_options=YEAR_LEVEL_OPTIONS,
            )
        except ValueError as error:
            flash(str(error), "warn")
            repository = AdminRepository(get_db())
            return render_template(
                "admin/student_edit.html",
                student=student,
                courses=repository.list_courses(),
                completed_course_codes=request.form.getlist("completed_course_codes"),
                program_options=PROGRAM_OPTIONS,
                form_data=request.form,
                year_level_options=YEAR_LEVEL_OPTIONS,
            )
        flash("Student record and verified academic history updated.", "ok")
        return redirect(url_for("admin.students"))
    repository = AdminRepository(get_db())
    return render_template(
        "admin/student_edit.html",
        student=student,
        courses=repository.list_courses(),
        completed_course_codes=repository.completed_course_codes(student_id),
        program_options=PROGRAM_OPTIONS,
        form_data=None,
        year_level_options=YEAR_LEVEL_OPTIONS,
    )

@admin_bp.post("/students/<int:student_id>/delete")
@admin_required
def delete_student(student_id):
    _, _, _, service = _service()
    try:
        service.delete_student(g.current_user.id, student_id)
    except NotFoundError:
        abort(404)
    flash("Student deleted.", "ok")
    return redirect(url_for("admin.students"))


@admin_bp.get("/enrollments")
@admin_required
def enrollments():
    rows = AdminRepository(get_db()).list_enrollments()
    return render_template("admin/enrollments.html", enrollments=rows)


@admin_bp.post("/enrollments/<int:enrollment_id>/delete")
@admin_required
def delete_enrollment(enrollment_id):
    _, _, _, service = _service()
    service.delete_enrollment(g.current_user.id, enrollment_id)
    flash("Enrollment removed.", "ok")
    return redirect(url_for("admin.enrollments"))


@admin_bp.get("/courses")
@admin_required
def courses():
    repository = AdminRepository(get_db())
    return render_template(
        "admin/courses.html",
        courses=repository.list_courses_with_sections(),
        instructors=repository.list_instructors(),
    )


@admin_bp.route("/courses/new", methods=["GET", "POST"])
@admin_required
def create_course():
    if request.method == "POST":
        try:
            code = _service()[3].create_course(g.current_user.id, request.form)
        except (ValueError, ConflictError) as error:
            flash(str(error), "warn")
            return render_template(
                "admin/course_form.html", **_course_form_context(form_data=request.form)
            )
        flash(f"Course {code} created.", "ok")
        return redirect(url_for("admin.courses"))
    return render_template("admin/course_form.html", **_course_form_context())

@admin_bp.route("/courses/<code>/edit", methods=["GET", "POST"])
@admin_required
def edit_course(code: str):
    repository = AdminRepository(get_db())
    course = repository.get_course(code)
    if course is None:
        abort(404)
    if request.method == "POST":
        try:
            _service()[3].update_course(g.current_user.id, code, request.form)
        except (ValueError, ConflictError) as error:
            flash(str(error), "warn")
            return render_template(
                "admin/course_form.html",
                **_course_form_context(course=course, form_data=request.form),
            )
        flash(f"Course {code} updated.", "ok")
        return redirect(url_for("admin.courses"))
    return render_template("admin/course_form.html", **_course_form_context(course=course))


@admin_bp.post("/courses/<code>/delete")
@admin_required
def delete_course(code: str):
    try:
        _service()[3].delete_course(g.current_user.id, code)
    except NotFoundError:
        abort(404)
    except ConflictError as error:
        flash(str(error), "warn")
    else:
        flash(f"Course {code} and its unused sections were deleted.", "ok")
    return redirect(url_for("admin.courses"))


@admin_bp.route("/courses/<code>/sections/new", methods=["GET", "POST"])
@admin_required
def create_section(code: str):
    repository = AdminRepository(get_db())
    course = repository.get_course(code)
    if course is None:
        abort(404)
    if request.method == "POST":
        try:
            _service()[3].create_section(g.current_user.id, code, request.form)
        except (ValueError, ConflictError) as error:
            flash(str(error), "warn")
            return render_template(
                "admin/section_form.html",
                **_section_form_context(course, form_data=request.form),
            )
        flash(f"A section for {code} was created.", "ok")
        return redirect(url_for("admin.courses"))
    return render_template("admin/section_form.html", **_section_form_context(course))


@admin_bp.route("/sections/<int:section_id>/edit", methods=["GET", "POST"])
@admin_required
def edit_section(section_id: int):
    repository = AdminRepository(get_db())
    section = repository.get_section(section_id)
    if section is None:
        abort(404)
    course = repository.get_course(section["course_code"])
    if request.method == "POST":
        try:
            _service()[3].update_section(g.current_user.id, section_id, request.form)
        except (ValueError, ConflictError) as error:
            flash(str(error), "warn")
            return render_template(
                "admin/section_form.html",
                **_section_form_context(course, section=section, form_data=request.form),
            )
        flash("Section updated.", "ok")
        return redirect(url_for("admin.courses"))
    return render_template(
        "admin/section_form.html", **_section_form_context(course, section=section)
    )


@admin_bp.post("/sections/<int:section_id>/delete")
@admin_required
def delete_section(section_id: int):
    try:
        _service()[3].delete_section(g.current_user.id, section_id)
    except NotFoundError:
        abort(404)
    except ConflictError as error:
        flash(str(error), "warn")
    else:
        flash("Section deleted.", "ok")
    return redirect(url_for("admin.courses"))


@admin_bp.post("/sections/<int:section_id>/assign-instructor")
@admin_required
def assign_instructor(section_id: int):
    instructor_id = request.form.get("instructor_id", type=int)
    try:
        _service()[3].assign_instructor(g.current_user.id, section_id, instructor_id)
    except NotFoundError:
        abort(404)
    except ConflictError as error:
        flash(str(error), "warn")
        return redirect(url_for("admin.courses"))
    flash("Section instructor assignment updated.", "ok")
    return redirect(url_for("admin.courses"))


@admin_bp.get("/database")
@admin_required
def database():
    return render_template("admin/database.html", tables=AdminRepository(get_db()).table_overview())
