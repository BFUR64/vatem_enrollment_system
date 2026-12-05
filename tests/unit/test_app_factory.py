import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from vatem.config import ConfigurationError, Settings


def test_create_app_uses_isolated_test_configuration(tmp_path):
    from vatem import create_app

    database_path = tmp_path / "isolated.db"
    app = create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "test-secret",
            "DATABASE_PATH": database_path,
            "WTF_CSRF_ENABLED": False,
        }
    )

    assert app.config["TESTING"] is True
    assert app.config["DATABASE_PATH"] == database_path
    assert app.extensions["settings"].database_path == database_path
    assert not database_path.exists()


def test_importing_app_does_not_create_database(tmp_path):
    isolated_root = tmp_path / "isolated_import"
    isolated_root.mkdir()
    shutil.copy2("app.py", isolated_root / "app.py")
    database_path = isolated_root / "vatem.db"
    env = os.environ.copy()
    repository_root = Path(__file__).resolve().parents[2]
    dependency_paths = [
        entry for entry in sys.path
        if "site-packages" in entry or "dist-packages" in entry
    ]
    env["PYTHONPATH"] = os.pathsep.join(
        (str(isolated_root), str(repository_root), *dependency_paths)
    )
    env.pop("COVERAGE_PROCESS_START", None)
    env.pop("COVERAGE_PROCESS_CONFIG", None)
    for key in ("COV_CORE_SOURCE", "COV_CORE_CONFIG", "COV_CORE_DATAFILE", "COV_CORE_BRANCH"):
        env.pop(key, None)

    result = subprocess.run(
        [sys.executable, "-c", "import app"],
        cwd=isolated_root,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr
    assert not database_path.exists()


@pytest.mark.parametrize(
    "overrides",
    (
        {"APP_ENV": "staging"},
        {"APP_ENV": "production", "SECRET_KEY": "strong-key", "FLASK_DEBUG": "1"},
        {"APP_ENV": "production", "SECRET_KEY": "strong-key", "WTF_CSRF_ENABLED": False},
    ),
)
def test_non_development_configuration_rejects_insecure_settings(overrides):
    with pytest.raises(ConfigurationError):
        Settings.from_env(overrides)
