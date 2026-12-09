from __future__ import annotations

from flask import Blueprint, flash, redirect, render_template, request, session, url_for

from ..domain.validation import RegistrationInput
from ..repositories.users import UserRepository
from ..services.auth import AuthService
from ..services.errors import ConflictError, ValidationServiceError
from .database import get_db
from ..domain.programs import PROGRAM_OPTIONS, YEAR_LEVEL_OPTIONS
auth_bp = Blueprint("auth", __name__)


def _destination(user) -> str:
    endpoints = {
        "admin": "admin.dashboard",
        "instructor": "instructor.dashboard",
        "student": "student.dashboard",
    }
    return url_for(endpoints.get(user.role, "student.dashboard"))


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        user = AuthService(UserRepository(get_db())).authenticate(
            request.form.get("email", ""), request.form.get("password", "")
        )
        if user is not None:
            session.clear()
            session["user_id"] = user.id
            return redirect(_destination(user))
        return render_template(
            "login.html",
            error="Incorrect email or password.",
            email=request.form.get("email", ""),
        )
    return render_template("login.html", error=None, email="")


@auth_bp.route("/signup", methods=["GET", "POST"])
def signup():
    fields = (
        "first_name", "last_name", "phone", "email", "program", "year_level",
        "address", "elementary", "secondary", "last_school", "hs_strand", "lrn",
        "civil_status", "gender", "dob", "pob", "nationality", "religion",
    )

    form = {field: "" for field in fields}
    errors = {}

    if request.method == "POST":

        # Retrieve submitted form information
        form = {
            field: request.form.get(field, "").strip()
            for field in fields
        }

        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        # 1. Validate academic program
        if form["program"] not in PROGRAM_OPTIONS:
            errors["program"] = "Please select a valid academic program."

        # 2. Validate year level
        try:
            year_level = int(form["year_level"])

            if year_level not in YEAR_LEVEL_OPTIONS:
                raise ValueError

        except (TypeError, ValueError):
            year_level = None
            errors["year_level"] = "Please select a valid year level."

        # 3. Validate password confirmation
        if not password:
            errors["password"] = "Password is required."

        if password != confirm_password:
            errors["confirm_password"] = "Passwords do not match."

        # 4. Continue only if initial validation passes
        if not errors:

            registration_input = RegistrationInput(
                first_name=form["first_name"],
                last_name=form["last_name"],
                phone=form["phone"],
                email=form["email"],
                password=password,
                program=form["program"],
                year_level=year_level,
                address=form["address"],
                elementary=form["elementary"],
                secondary=form["secondary"],
                last_school=form["last_school"],
                hs_strand=form["hs_strand"],
                lrn=form["lrn"],
                civil_status=form["civil_status"],
                gender=form["gender"],
                dob=form["dob"],
                pob=form["pob"],
                nationality=form["nationality"],
                religion=form["religion"],
            )

            try:
                connection = get_db()

                user = AuthService(
                    UserRepository(connection),
                    connection
                ).register_student(registration_input)

            except ValidationServiceError as error:
                errors.update(error.errors)

            except ConflictError:
                errors["email"] = (
                    "This email address is already registered. "
                    "Please use another email."
                )

            else:
                session.clear()
                session["user_id"] = user.id

                flash(
                    "Welcome to Vatem State University. Your account is ready.",
                    "ok"
                )

                return redirect(url_for("student.dashboard"))

    return render_template(
        "signup.html",
        form=form,
        errors=errors,
        program_options=PROGRAM_OPTIONS,
        year_level_options=YEAR_LEVEL_OPTIONS
    )

@auth_bp.post("/logout")
def logout():
    session.clear()
    return redirect(url_for("auth.login"))
