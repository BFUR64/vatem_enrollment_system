from __future__ import annotations

import sqlite3

from flask import Flask, render_template
from flask_wtf.csrf import CSRFError


def _is_schema_error(error: sqlite3.OperationalError) -> bool:
    message = str(error).lower()
    return "no such table" in message or "no such column" in message


def init_app(app: Flask) -> None:
    @app.errorhandler(CSRFError)
    def csrf_error(error: CSRFError):
        return render_template(
            "error.html", code=400, message="Invalid or missing CSRF token."
        ), 400

    @app.errorhandler(403)
    def forbidden(_error):
        return render_template(
            "error.html", code=403, message="You are not allowed to do that."
        ), 403

    @app.errorhandler(404)
    def not_found(_error):
        return render_template(
            "error.html", code=404, message="The requested resource was not found."
        ), 404

    @app.errorhandler(sqlite3.OperationalError)
    def database_error(error: sqlite3.OperationalError):
        if _is_schema_error(error):
            return render_template(
                "error.html",
                code=503,
                title="Database setup required",
                heading="Database setup required",
                message="This application database has not been initialized yet.",
                setup_command=".venv/bin/python -m flask --app app db-upgrade",
            ), 503
        return render_template(
            "error.html",
            code=500,
            message="The database request could not be completed.",
        ), 500
