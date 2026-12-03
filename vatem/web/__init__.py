from .admin import admin_bp
from .auth import auth_bp
from .instructor import instructor_bp
from .student import student_bp


def register_blueprints(app) -> None:
    app.register_blueprint(auth_bp)
    app.register_blueprint(student_bp)
    app.register_blueprint(instructor_bp)
    app.register_blueprint(admin_bp)
