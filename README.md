# VATEM Enrollment

VATEM Enrollment is a small server-rendered Flask application for student
accounts, instructor teaching workflows, course sections, enrollment, profiles,
and administrator management.
It is intentionally a modular monolith: one Flask process, SQLite persistence,
and explicit application boundaries instead of an ORM or a distributed setup.

The current interface is a minimal operational UI. The modernization work
prioritizes maintainability, safe startup, reproducible setup, explicit
migrations, and testable enrollment rules over preserving the original visual
design or exact route wording.

## Capabilities

- Student registration, login, profile updates, course browsing, enrollment,
  schedule-conflict checks, capacity checks, and course dropping.
- Instructor login, assigned-section dashboards, and read-only class rosters.
- Administrator dashboard, student/instructor account oversight, course and
  section create/edit/delete workflows, instructor assignment, enrollment
  removal, verified academic history, and read-only database views.
- Enrollment eligibility checks for verified prerequisites, minimum year level,
  and permitted academic programs.
- Expanded student registration/profile fields and a larger demonstration
  catalog (10 sample courses with matching section offerings).
- Responsive server-rendered frontend with accessible forms, explicit enrollment
  states, section capacity feedback, weekly calendars, and mobile layouts.
- Versioned SQLite migrations with a compatibility path for the known legacy
  schema.
- Explicit demo-data seeding and migration-gated administrator/instructor CLI
  commands.
- CSRF protection for mutating browser forms when enabled.

## Requirements and setup

Python 3.11 or newer is required. The repository pins runtime and development
packages in `requirements.txt`. From the repository root:

```text
python3 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -r requirements.txt
```

The application uses `vatem.db` by default. Apply the schema explicitly before
starting a new or compatible existing database:

```text
.venv/bin/python -m flask --app app db-upgrade
```

Do this before logging in or creating an account. If the server is started
first, database-backed requests show a setup page with the same command rather
than an opaque server error. Migrations are intentionally explicit so the
application never changes a database schema silently during a web request.

For local demonstration data, provide a password explicitly:

```text
.venv/bin/python -m flask --app app seed-demo
```

Create or promote an administrator with a password of at least 12 characters:

```text
.venv/bin/python -m flask --app app create-admin --email admin@example.test
```

Create or promote an instructor account through the administrator CLI:

```text
.venv/bin/python -m flask --app app create-instructor --email instructor@example.test
```

Public signup always creates a student account. Administrators maintain courses and sections, assign instructors, and record
verified student course completions from the admin workspace. Course enrollment
checks prerequisites, the student's year level, and eligible program settings.
Students, instructors, and administrators are routed to separate workspaces
after login; role checks are enforced on the server for every protected route.
The included catalog is demonstration data and should be replaced with the
institution's approved courses, schedules, program names, and prerequisites.

See [ADMIN_SETUP.txt](ADMIN_SETUP.txt)
for the backup and administrator setup procedure. Do not run migration or seed
commands against a valuable database without a backup.

## Run the application

```text
.venv/bin/python -m flask --app app run
```

The development server is available at `http://127.0.0.1:5000/`. Use a
production WSGI server and a non-default `SECRET_KEY` for any deployment that
is not local development. This project is designed for local or internal use;
SQLite write concurrency is intentionally bounded.

## Configuration

Configuration is read by `vatem.config.Settings` and can be supplied through
the environment or `create_app` test overrides:

| Variable | Meaning | Default |
| --- | --- | --- |
| `APP_ENV` | Environment name | `testing` when `TESTING` is true, otherwise `development` |
| `SECRET_KEY` | Flask session and CSRF secret | development placeholder; replace outside development |
| `DATABASE_PATH` | SQLite file path | repository `vatem.db` |
| `MIGRATIONS_PATH` | SQL migration directory | repository `migrations` |
| `FLASK_DEBUG` | Flask debug flag | true in development, false otherwise |
| `TESTING` | Enable Flask testing behavior | false |
| `WTF_CSRF_ENABLED` | Enable Flask-WTF CSRF checks | true |

Production configuration rejects the default development secret. Existing
browser sessions are not considered migration-stable and may need to be
recreated after deployment. Any non-development/testing environment also
rejects debug mode and disabling CSRF.

## Verification commands

Run the suites separately when diagnosing a layer, or run the full suite:

```text
.venv/bin/python -m pytest tests/unit
.venv/bin/python -m pytest tests/integration
.venv/bin/python -m pytest tests/system
.venv/bin/python -m pytest
.venv/bin/python -m pytest --cov=vatem --cov-report=term-missing
.venv/bin/ruff check .
.venv/bin/python -m flask --app app routes
```

The test suite uses temporary SQLite databases and explicit fixtures. The
coverage command reports the current measurement; no coverage percentage is
treated as a project contract.

## Repository structure

```text
app.py                         compatibility entry point
vatem/__init__.py              application factory
vatem/config.py                immutable environment configuration
vatem/domain/                  Flask/SQLite-free rules and entities
vatem/services/                use cases and transaction boundaries
vatem/repositories/            explicit SQLite persistence adapters
vatem/db/                      connections, migrations, seed, CLI, transactions
vatem/web/                     Flask blueprints, role guards, request DB, templates/static
migrations/                    ordered SQL schema changes
tests/unit                     pure rules and factory/documentation checks
tests/integration              migrations, repositories, and services
tests/system                   Flask workflows and CLI behavior
```

Read [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md),
[docs/DATA_MODEL.md](docs/DATA_MODEL.md),
and [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md)
for implementation details and maintenance guidance.

## Scope and limitations

The application deliberately remains a single deployable Flask process using
SQLite. It does not provide a public API, distributed locking, audit history,
waitlists, billing, grading, registrar integrations, or internet-scale abuse
controls. Enrollment writes use `BEGIN IMMEDIATE` and database constraints for
the supported single-process/internal deployment model; a future high-write
deployment would need an operational database and a concurrency review.
