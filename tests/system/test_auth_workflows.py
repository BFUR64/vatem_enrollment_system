import re
from pathlib import Path

import pytest

from vatem import create_app


def csrf_token(client, path):
    response = client.get(path)
    assert response.status_code == 200
    match = re.search(rb'name="csrf_token" value="([^"]+)"', response.data)
    assert match, f"CSRF token missing from {path}"
    return match.group(1).decode()


def test_unauthenticated_user_is_redirected_from_dashboard(client):
    response = client.get("/dashboard")

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/login")


def test_post_without_csrf_token_is_rejected(client):
    response = client.post(
        "/login",
        data={
            "email": "jamie@vatem.edu",
            "password": "safe-test-password1"
        },
    )

    assert response.status_code == 400


def test_post_with_invalid_csrf_token_is_rejected(client):
    response = client.post(
        "/login",
        data={
            "csrf_token": "invalid-token",
            "email": "jamie@vatem.edu",
            "password": "safe-test-password1",
        },
    )

    assert response.status_code == 400


def test_registration_logs_in_and_logout_clears_session(client):
    token = csrf_token(client, "/signup")

    response = client.post(
        "/signup",
        data={
            "csrf_token": token,
            "first_name": "Ana",
            "last_name": "Cruz",
            "phone": "+63 917 123 4567",
            "email": "ana@example.test",
            "password": "secret123",
            "confirm_password": "secret123",
            "program": "BS Information Technology",
            "year_level": "1",
        },
        follow_redirects=True,
    )

    assert response.status_code == 200
    assert b"Welcome" in response.data
    assert client.get("/dashboard").status_code == 200

    assert client.post("/logout").status_code == 400

    token = csrf_token(client, "/dashboard")

    assert client.post(
        "/logout",
        data={"csrf_token": token}
    ).status_code == 302

    assert client.get("/dashboard").status_code == 302


def test_login_rejects_bad_password(client):
    token = csrf_token(client, "/login")

    response = client.post(
        "/login",
        data={
            "csrf_token": token,
            "email": "jamie@vatem.edu",
            "password": "wrong"
        },
    )

    assert response.status_code == 200
    assert b"Incorrect email or password" in response.data


@pytest.mark.parametrize(
    ("path", "data"),
    [
        (
            "/login",
            {
                "email": "jamie@vatem.edu",
                "password": "safe-test-password1"
            },
        ),
        (
            "/signup",
            {
                "first_name": "Ana",
                "last_name": "Cruz",
                "phone": "+63 917 123 4567",
                "email": "ana@example.test",
                "password": "secret123",
                "confirm_password": "secret123",
                "program": "BS Information Technology",
                "year_level": "1",
            },
        ),
    ],
)
def test_auth_requests_explain_when_database_has_not_been_migrated(
    tmp_path: Path, path: str, data: dict[str, str]
):
    app = create_app(
        {
            "TESTING": True,
            "PROPAGATE_EXCEPTIONS": False,
            "SECRET_KEY": "test-secret",
            "WTF_CSRF_ENABLED": False,
            "DATABASE_PATH": tmp_path / "unmigrated.db",
        }
    )

    response = app.test_client().post(path, data=data)

    assert response.status_code == 503
    assert b"Database setup required" in response.data
    assert b"db-upgrade" in response.data