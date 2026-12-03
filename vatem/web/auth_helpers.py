from __future__ import annotations

from functools import wraps

from flask import abort, g, redirect, session, url_for

from ..repositories.users import UserRepository
from .database import get_db


def load_current_user():
    user_id = session.get("user_id")
    g.current_user = UserRepository(get_db()).get_by_id(user_id) if user_id else None
    return g.current_user


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if g.get("current_user") is None:
            return redirect(url_for("auth.login"))
        return view(*args, **kwargs)

    return wrapped


def role_required(*roles):
    def decorator(view):
        @wraps(view)
        @login_required
        def wrapped(*args, **kwargs):
            if g.current_user.role not in roles:
                abort(403)
            return view(*args, **kwargs)

        return wrapped

    return decorator


student_required = role_required("student")
instructor_required = role_required("instructor")
admin_required = role_required("admin")
