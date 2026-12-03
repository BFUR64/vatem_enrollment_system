# Development Guide

## Bootstrap

Use a project-local virtual environment so the host Python installation is
unchanged:

```text
python3 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -r requirements.txt
```

The dependency file pins the Flask runtime, Flask-WTF CSRF support, pytest and
coverage tooling, and Ruff. Re-run the install command after changing the
dependency file. The supported interpreter floor is Python 3.11; the current
environment may be newer.

## Database lifecycle

Back up an existing `vatem.db` before any schema operation. Apply migrations
explicitly:

```text
.venv/bin/python -m flask --app app db-upgrade
```

The migration runner records applied SQL filenames in `schema_migrations` and
applies each file once. A fresh database receives the complete schema. A
database matching the known legacy tables is baselined, receives the missing
`users.role` column when necessary, and then receives the new indexes. Unknown
or incomplete shapes fail with a migration error instead of being reset.

Demo data is separate from schema changes and requires an explicit password:

```text
.venv/bin/python -m flask --app app seed-demo
```

Administrator setup is also explicit and migration-gated:

```text
.venv/bin/python -m flask --app app create-admin --email admin@example.test
```

The command creates an admin or promotes an existing account without deleting
that account's enrollments. See `ADMIN_SETUP.txt` for the operational checklist.

Instructor setup is explicit and migration-gated as well:

```text
.venv/bin/python -m flask --app app create-instructor --email instructor@example.test
```

Public signup creates students only. Administrators assign instructors to
sections from the admin course-management screen. The three route families are
separated by server-side role guards: student enrollment/calendar routes,
instructor teaching/roster routes, and administrator management routes.

## Run and inspect

```text
.venv/bin/python -m flask --app app run
.venv/bin/python -m flask --app app routes
```

Useful environment overrides include `DATABASE_PATH`, `MIGRATIONS_PATH`,
`APP_ENV`, `SECRET_KEY`, `FLASK_DEBUG`, and `WTF_CSRF_ENABLED`. Tests pass
explicit temporary paths and secrets to `create_app`; avoid pointing tests at a
developer's real database. Non-development/testing environments reject the
default secret, debug mode, and disabled CSRF.

## Test layers

The test layout mirrors the architecture:

- `tests/unit` covers pure domain policy, validation, factory behavior, and
  documentation path/command checks. These tests should not need a real app
  database.
- `tests/integration` covers migrations, real SQLite repositories, service
  transactions, password hashing, and rollback/constraint behavior.
- `tests/system` uses Flask's test client and CLI runner for authentication,
  student, instructor, admin, and account setup workflows.

Run focused checks or the complete verification matrix:

```text
.venv/bin/python -m pytest tests/unit
.venv/bin/python -m pytest tests/integration
.venv/bin/python -m pytest tests/system
.venv/bin/python -m pytest
.venv/bin/python -m pytest --cov=vatem --cov-report=term-missing
.venv/bin/ruff check .
```

Do not report a coverage percentage or passing command without running the
corresponding command. Coverage is a diagnostic measurement; the most
important contract is that domain, persistence/service, and browser workflow
tests remain meaningful and isolated.

## Change rules

1. Keep domain policy free of Flask and SQLite imports.
2. Keep SQL in repositories or database infrastructure, not in route modules.
3. Put multi-write transaction boundaries in services. Use the transaction
   helper for writes that must be serialized or rolled back together.
4. Add or update a test before changing an enrollment rule, migration behavior,
   or security boundary.
5. Add a numbered SQL migration for schema changes. Never silently delete or
   recreate a user database.
6. Keep demo data and administrator setup explicit; never seed or mutate on
   import.
7. Run Ruff and the relevant test layer before handing off a change.

## Migration and compatibility notes

The compatibility path targets the known original schema and preserves data
after a backup. It is not a general historical-schema repair tool. If a local
database has a different shape, copy it, inspect it, and create a deliberate
upgrade path before using it with the application. Browser sessions do not
need to survive the modernization.

## Scope limits

This is a local/internal single-process application. SQLite's `BEGIN IMMEDIATE`
enrollment transaction protects the capacity decision for the supported
deployment model, but it is not a replacement for a larger database and
operational concurrency design. Audit history, public APIs, waitlists,
registrar integration, and internet-scale abuse controls are intentionally
outside the current scope.
