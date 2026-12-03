from __future__ import annotations

from pathlib import Path

import click
from flask import Flask

from ..repositories.admin import AdminRepository
from ..repositories.enrollments import EnrollmentRepository
from ..repositories.users import UserRepository
from ..services.admin import AdminService
from ..services.errors import ConflictError
from .connection import open_connection
from .migrations import upgrade_database
from .seed import seed_demo_data


def init_app(app: Flask) -> None:
    @app.cli.command("db-upgrade")
    def db_upgrade() -> None:
        connection = open_connection(Path(app.config["DATABASE_PATH"]))
        try:
            applied = upgrade_database(connection, Path(app.config["MIGRATIONS_PATH"]))
        finally:
            connection.close()
        click.echo(f"Applied {len(applied)} migration(s).")

    @app.cli.command("seed-demo")
    @click.option("--password", prompt=True, hide_input=True, confirmation_prompt=True)
    def seed_demo(password: str) -> None:
        connection = open_connection(Path(app.config["DATABASE_PATH"]))
        try:
            upgrade_database(connection, Path(app.config["MIGRATIONS_PATH"]))
            seed_demo_data(connection, password)
        finally:
            connection.close()
        click.echo("Demo data seeded.")

    @app.cli.command("create-admin")
    @click.option("--email", prompt="Admin email")
    def create_admin(email: str) -> None:
        connection = open_connection(Path(app.config["DATABASE_PATH"]))
        try:
            try:
                applied = {
                    row[0]
                    for row in connection.execute("SELECT name FROM schema_migrations")
                }
            except Exception as error:
                raise click.ClickException(
                    "Database migrations must be applied before creating an admin."
                ) from error
            required = {path.name for path in Path(app.config["MIGRATIONS_PATH"]).glob("*.sql")}
            if not required <= applied:
                raise click.ClickException(
                    "Database migrations must be applied before creating an admin."
                )
            password = click.prompt("Admin password", hide_input=True, confirmation_prompt=True)
            if len(password) < 12:
                raise click.ClickException("Use an admin password of at least 12 characters.")
            first_name = click.prompt("First name", default="System")
            last_name = click.prompt("Last name", default="Administrator")
            service = AdminService(
                connection,
                UserRepository(connection),
                EnrollmentRepository(connection),
                AdminRepository(connection),
            )
            service.create_or_promote_admin(email, password, first_name, last_name)
        except ValueError as error:
            raise click.ClickException(str(error)) from error
        finally:
            connection.close()
        click.echo("Administrator account created or promoted.")

    @app.cli.command("create-instructor")
    @click.option("--email", prompt="Instructor email")
    def create_instructor(email: str) -> None:
        connection = open_connection(Path(app.config["DATABASE_PATH"]))
        try:
            try:
                applied = {
                    row[0]
                    for row in connection.execute("SELECT name FROM schema_migrations")
                }
            except Exception as error:
                raise click.ClickException(
                    "Database migrations must be applied before creating an instructor."
                ) from error
            required = {path.name for path in Path(app.config["MIGRATIONS_PATH"]).glob("*.sql")}
            if not required <= applied:
                raise click.ClickException(
                    "Database migrations must be applied before creating an instructor."
                )
            password = click.prompt(
                "Instructor password", hide_input=True, confirmation_prompt=True
            )
            if len(password) < 12:
                raise click.ClickException("Use an instructor password of at least 12 characters.")
            first_name = click.prompt("First name", default="Teaching")
            last_name = click.prompt("Last name", default="Staff")
            service = AdminService(
                connection,
                UserRepository(connection),
                EnrollmentRepository(connection),
                AdminRepository(connection),
            )
            service.create_or_promote_instructor(email, password, first_name, last_name)
        except (ValueError, ConflictError) as error:
            raise click.ClickException(str(error)) from error
        finally:
            connection.close()
        click.echo("Instructor account created or promoted.")
