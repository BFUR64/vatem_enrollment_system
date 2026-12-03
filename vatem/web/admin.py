from __future__ import annotations

from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from ..repositories.admin import AdminRepository
from ..repositories.enrollments import EnrollmentRepository
from ..repositories.users import UserRepository
from ..services.admin import AdminService
from ..services.errors import ConflictError, NotFoundError
from .auth_helpers import admin_required
from .database import get_db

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


@admin_bp.get("/instructors")
@admin_required
def instructors():
    rows = AdminRepository(get_db()).list_instructors()
    return render_template("admin/instructors.html", instructors=rows)


@admin_bp.route("/students/<int:student_id>/edit", methods=["GET", "POST"])
@admin_required
def edit_student(student_id):
    _, users, _, service = _service()
    student = users.get_by_id(student_id)
    if student is None or student.role != "student":
        abort(404)
    if request.method == "POST":
        try:
            service.update_student(
                g.current_user.id,
                student_id,
                {
                    key: request.form.get(key, "").strip() or None
                    for key in ("first_name", "last_name", "email", "phone", "program")
                },
            )
        except ConflictError:
            flash("That email is already used by another account.", "warn")
            return redirect(url_for("admin.edit_student", student_id=student_id))
        flash("Student record updated.", "ok")
        return redirect(url_for("admin.students"))
    return render_template("admin/student_edit.html", student=student)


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


@admin_bp.post("/sections/<int:section_id>/assign-instructor")
@admin_required
def assign_instructor(section_id: int):
    instructor_id = request.form.get("instructor_id", type=int)
    try:
        _service()[3].assign_instructor(g.current_user.id, section_id, instructor_id)
    except NotFoundError:
        abort(404)
    flash("Section instructor assignment updated.", "ok")
    return redirect(url_for("admin.courses"))


@admin_bp.get("/database")
@admin_required
def database():
    return render_template("admin/database.html", tables=AdminRepository(get_db()).table_overview())
