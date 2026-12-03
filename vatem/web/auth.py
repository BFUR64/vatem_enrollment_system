from __future__ import annotations

from flask import Blueprint, flash, redirect, render_template, request, session, url_for

from ..domain.validation import RegistrationInput
from ..repositories.users import UserRepository
from ..services.auth import AuthService
from ..services.errors import ConflictError, ValidationServiceError
from .database import get_db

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
    form = {field: "" for field in ("first_name", "last_name", "phone", "email")}
    errors = {}
    if request.method == "POST":
        form = {field: request.form.get(field, "") for field in form}
        input = RegistrationInput(
            first_name=form["first_name"],
            last_name=form["last_name"],
            phone=form["phone"],
            email=form["email"],
            password=request.form.get("password", ""),
        )
        try:
            connection = get_db()
            user = AuthService(UserRepository(connection), connection).register_student(input)
        except ValidationServiceError as error:
            errors = error.errors
        except ConflictError:
            errors["email"] = "An account with this email already exists"
        else:
            session.clear()
            session["user_id"] = user.id
            flash("Welcome to Vatem State University. Your account is ready.", "ok")
            return redirect(url_for("student.dashboard"))
    return render_template("signup.html", form=form, errors=errors)


@auth_bp.post("/logout")
def logout():
    session.clear()
    return redirect(url_for("auth.login"))
