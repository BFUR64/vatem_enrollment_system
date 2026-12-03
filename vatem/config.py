from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path


class ConfigurationError(ValueError):
    """Raised when environment/configuration values cannot be used safely."""


def _as_bool(value: object, *, default: bool = False) -> bool:
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    app_env: str
    secret_key: str
    database_path: Path
    testing: bool
    debug: bool
    csrf_enabled: bool
    migrations_path: Path

    @classmethod
    def from_env(
        cls,
        overrides: Mapping[str, object] | None = None,
        environ: Mapping[str, str] | None = None,
    ) -> Settings:
        values: dict[str, object] = dict(environ or os.environ)
        values.update(overrides or {})

        testing = _as_bool(values.get("TESTING"))
        app_env = str(values.get("APP_ENV") or ("testing" if testing else "development"))
        debug = _as_bool(values.get("FLASK_DEBUG"), default=app_env == "development")
        csrf_enabled = _as_bool(values.get("WTF_CSRF_ENABLED"), default=True)

        secret_key = str(values.get("SECRET_KEY") or "dev-secret-change-me")
        non_local_environment = app_env not in {"development", "testing"}
        if non_local_environment and secret_key == "dev-secret-change-me":
            raise ConfigurationError("SECRET_KEY must be set to a non-default value")
        if non_local_environment and debug:
            raise ConfigurationError("FLASK_DEBUG must be disabled outside development/testing")
        if non_local_environment and not csrf_enabled:
            raise ConfigurationError(
                "WTF_CSRF_ENABLED cannot be disabled outside development/testing"
            )

        database_value = values.get("DATABASE_PATH")
        database_path = (
            Path(database_value)
            if database_value
            else Path(__file__).resolve().parent.parent / "vatem.db"
        )

        migrations_value = values.get("MIGRATIONS_PATH")
        migrations_path = (
            Path(migrations_value)
            if migrations_value
            else Path(__file__).resolve().parent.parent / "migrations"
        )

        return cls(
            app_env=app_env,
            secret_key=secret_key,
            database_path=database_path,
            testing=testing,
            debug=debug,
            csrf_enabled=csrf_enabled,
            migrations_path=migrations_path,
        )
