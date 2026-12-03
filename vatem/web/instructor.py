from __future__ import annotations

from flask import Blueprint, abort, g, render_template

from ..repositories.catalog import CatalogRepository
from ..repositories.enrollments import EnrollmentRepository
from ..services.errors import NotFoundError
from ..services.instructor import InstructorService
from .auth_helpers import instructor_required
from .database import get_db

instructor_bp = Blueprint("instructor", __name__, url_prefix="/instructor")


def _service() -> InstructorService:
    connection = get_db()
    return InstructorService(CatalogRepository(connection), EnrollmentRepository(connection))


@instructor_bp.get("")
@instructor_required
def dashboard():
    sections = _service().sections_for(g.current_user.id)
    return render_template("instructor/dashboard.html", sections=sections)


@instructor_bp.get("/sections/<int:section_id>")
@instructor_required
def section_detail(section_id: int):
    try:
        assignment, roster = _service().section_with_roster(g.current_user.id, section_id)
    except NotFoundError:
        abort(404)
    return render_template(
        "instructor/section_detail.html",
        assignment=assignment,
        roster=roster,
    )
