from pathlib import Path

import pytest
from werkzeug.security import generate_password_hash

from vatem import create_app
from vatem.db.migrations import upgrade_database
from vatem.db.seed import seed_demo_data
from vatem.web.database import get_db

MIGRATIONS = Path(__file__).resolve().parents[1] / "migrations"


@pytest.fixture
def app(tmp_path):
    app = create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "test-secret",
            "DATABASE_PATH": tmp_path / "system.db",
            "MIGRATIONS_PATH": MIGRATIONS,
        }
    )
    with app.app_context():
        connection = get_db()
        upgrade_database(connection, MIGRATIONS)
        seed_demo_data(connection, "safe-test-password1")
        connection.execute(
            """
            INSERT INTO users (first_name,last_name,email,password_hash,role)
            VALUES (?,?,?,?, 'admin')
            """,
            ("System", "Admin", "admin@example.test", generate_password_hash("admin123")),
        )
        connection.commit()
    return app


@pytest.fixture
def client(app):
    return app.test_client()
