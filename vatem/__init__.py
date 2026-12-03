from collections.abc import Mapping

from flask import Flask, g
from flask_wtf import CSRFProtect

from .config import Settings
from .db.cli import init_app as init_cli
from .web import register_blueprints
from .web.auth_helpers import load_current_user
from .web.database import init_app as init_database
from .web.errors import init_app as init_errors


def create_app(test_config: Mapping[str, object] | None = None) -> Flask:
    """Create a configured Flask application without touching the database."""
    settings = Settings.from_env(test_config)
    app = Flask(__name__, template_folder="web/templates", static_folder="web/static")
    app.config.from_mapping(
        APP_ENV=settings.app_env,
        SECRET_KEY=settings.secret_key,
        DATABASE_PATH=settings.database_path,
        TESTING=settings.testing,
        DEBUG=settings.debug,
        WTF_CSRF_ENABLED=settings.csrf_enabled,
        MIGRATIONS_PATH=settings.migrations_path,
    )
    app.extensions["settings"] = settings
    CSRFProtect(app)
    init_database(app)
    init_cli(app)

    @app.before_request
    def _load_user_for_request():
        load_current_user()

    app.context_processor(lambda: {"current_user": g.get("current_user")})
    register_blueprints(app)
    init_errors(app)
    return app
