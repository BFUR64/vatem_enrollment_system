# VATEM Architecture Modernization Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Transform the monolithic Flask/SQLite enrollment prototype into a reproducible, testable modular monolith with explicit domain, service, repository, database, and web boundaries.

**Architecture:** Keep one Flask deployment and SQLite, but introduce an app factory, typed configuration, Flask blueprints, pure enrollment/domain rules, application services, explicit SQLite repositories, and versioned SQL migrations. Routes coordinate HTTP only; services own use cases and transactions; repositories own SQL.

**Tech Stack:** Python 3.11+, Flask 3.x, SQLite, Flask-WTF CSRF protection, pytest, pytest-cov, Ruff, Jinja templates, Werkzeug password hashing.

**Spec:** [ARCHITECTURE_REFACTOR_PLAN.md](/home/terrance/Documents/SIA/vatem_enrollment/ARCHITECTURE_REFACTOR_PLAN.md)

## Global Constraints

- Python and Flask remain the application platform.
- SQLite remains the default datastore and the application remains a single deployable process.
- The current UI, route layout, and response wording are not contracts, but core enrollment concepts remain.
- Migration support targets the current known SQLite schema and preserves existing data after a required backup.
- The deployment target is local or internal use; secure defaults are required, but internet-scale protections are out of scope.
- Core enrollment semantics are one section per course, `base_taken` plus live enrollments for capacity, no conflict for adjacent time slots, and ordinary single-process SQLite concurrency.
- Administrator creation/promotion remains a CLI operation; deleting a student deletes their enrollment rows; audit history is out of scope.
- Existing profile fields and Werkzeug password hashes remain compatible; emails are case-insensitive; existing browser sessions need not survive.
- The domain layer must not import Flask or SQLite.
- Route modules must not contain raw SQL or own transaction commits.
- Importing `vatem` or `app` must not create, alter, migrate, or seed a database.
- No passing test, coverage percentage, or build result may be reported without executing the command.

## Review Focus

- **Import and startup side effects:** importing the app must not touch a database; pin this in Task 1’s factory test.
- **Legacy migration:** a current legacy database missing `users.role` must preserve user and enrollment data; pin this in Task 2’s migration test.
- **Capacity boundary and write serialization:** the last available seat must succeed and a full section must fail under an atomic transaction; pin this in Task 5’s enrollment-service tests.
- **Browser mutation security:** missing/invalid CSRF tokens and missing production secrets must fail safely; pin this in Task 6’s web/security tests.
- **Admin destructive operations:** deleting a student must remove enrollment rows without allowing an admin account to be deleted through the student endpoint; pin this in Task 5/6 admin tests.

## File Map

The implementation will create or modify these focused areas:

- `requirements.txt`, `pyproject.toml`: verified runtime/development dependencies and tool configuration.
- `app.py`: thin executable compatibility entry point that calls `vatem.create_app()`.
- `create_admin.py`: thin CLI wrapper around the application’s admin service.
- `vatem/config.py`, `vatem/__init__.py`: settings and application factory.
- `vatem/db/`: connection-independent migration, seed, and transaction infrastructure.
- `vatem/web/database.py`: Flask request-scoped connection lifecycle.
- `migrations/`: ordered SQL schema files.
- `vatem/domain/`: dataclasses, schedule rules, enrollment policy, validation, and domain errors.
- `vatem/repositories/`: explicit SQLite repositories and repository protocols.
- `vatem/services/`: authentication, catalog, enrollment, profile, and admin use cases.
- `vatem/web/`: auth, student, admin, error, and security adapters plus moved templates/static assets.
- `tests/unit`, `tests/integration`, `tests/system`: isolated domain, persistence/service, and Flask workflow tests.
- `README.md`, `docs/ARCHITECTURE.md`, `docs/DEVELOPMENT.md`, `docs/DATA_MODEL.md`: implementation documentation.
- `ARCHITECTURE_REFACTOR_PLAN.md`: status and deviation updates after implementation.

## Task 1: Reproducible Tooling and Application Factory

**Files:**

- Create: `pyproject.toml`
- Modify: `requirements.txt`
- Create: `vatem/__init__.py`
- Create: `vatem/config.py`
- Modify: `app.py`
- Create: `tests/conftest.py`
- Create: `tests/unit/test_app_factory.py`

**Interfaces:**

- `Settings.from_env(overrides: Mapping[str, object] | None = None, environ: Mapping[str, str] | None = None) -> Settings`
- `create_app(test_config: Mapping[str, object] | None = None) -> Flask`
- `app.extensions["settings"]` stores the resolved immutable `Settings` value.

- [ ] **Step 1: Add the failing factory and startup-safety tests**

  Add tests named `test_create_app_uses_isolated_test_configuration` and
  `test_importing_app_does_not_create_database`. The first passes a temporary
  `DATABASE_PATH`, `SECRET_KEY`, `TESTING=True`, and `WTF_CSRF_ENABLED=False`
  into `create_app` and asserts the resolved configuration is present. The
  second imports/reloads `app` with a temporary configured path and asserts the
  file does not exist after import.

- [ ] **Step 2: Run the focused tests and verify the expected failure**

  Run: `.venv/bin/python -m pytest tests/unit/test_app_factory.py -v`

  Expected: collection or assertion failure because the factory, settings, and
  isolated test configuration do not exist yet.

- [ ] **Step 3: Declare dependencies and test/lint configuration**

  Replace the unbounded Flask-only requirements with verified versions for
  Flask, Flask-WTF, pytest, pytest-cov, and Ruff that install on Python 3.11+;
  keep the final dependency file pinned or tightly constrained. Configure
  pytest test discovery under `tests/`, coverage for `vatem`, and Ruff with a
  Python 3.11 target and a repository-wide line-length rule.

- [ ] **Step 4: Implement `Settings` and `create_app`**

  Implement `Settings` as a frozen dataclass with `app_env`, `secret_key`,
  `database_path: Path`, `testing`, `debug`, `csrf_enabled`, and
  `migrations_path` fields. `Settings.from_env` must accept explicit test
  overrides, parse `DATABASE_PATH`, `FLASK_DEBUG`, and `SECRET_KEY`, and reject
  the insecure default secret outside testing/development. Implement
  `create_app(test_config)` to construct Flask without opening SQLite, load the
  settings, and leave blueprint/database registration hooks for later tasks.

- [ ] **Step 5: Replace the old entry point without preserving side effects**

  Change `app.py` to expose `app = create_app()` and run `app.run()` only under
  `if __name__ == "__main__"`; remove the old global `init_db()` call and all
  old route/database code from this entry point.

- [ ] **Step 6: Run focused tests and the static checks**

  Run: `.venv/bin/python -m pytest tests/unit/test_app_factory.py -v` and
  `.venv/bin/ruff check app.py vatem tests`

  Expected: the two factory tests pass, and Ruff reports no errors in the new
  skeleton.

- [ ] **Step 7: Create a checkpoint**

  If Git history is available, commit with
  `feat: add reproducible configuration and app factory`; this workspace is
  currently not a Git repository, so otherwise record the completed files as a
  local checkpoint and continue without inventing a commit.

## Task 2: SQLite Connection, Migrations, and Explicit Seed Data

**Files:**

- Create: `vatem/db/__init__.py`
- Create: `vatem/db/connection.py`
- Create: `vatem/db/migrations.py`
- Create: `vatem/db/seed.py`
- Create: `vatem/db/cli.py`
- Create: `vatem/web/database.py`
- Create: `migrations/001_initial_schema.sql`
- Create: `migrations/002_indexes_and_integrity.sql`
- Create: `tests/integration/test_migrations.py`
- Create: `tests/integration/test_seed.py`
- Modify: `vatem/__init__.py`
- Modify: `pyproject.toml`

**Interfaces:**

- `open_connection(database_path: Path) -> sqlite3.Connection`
- `upgrade_database(connection: sqlite3.Connection, migrations_path: Path) -> tuple[str, ...]`
- `seed_demo_data(connection: sqlite3.Connection, password: str) -> None`
- `init_app(app: Flask) -> None` in `vatem.web.database`
- Flask CLI commands: `db-upgrade` and `seed-demo --password TEXT`.

- [ ] **Step 1: Add failing migration tests**

  Add `test_upgrade_from_empty_database_creates_schema` asserting that an empty
  connection receives `schema_migrations`, `users`, `courses`, `sections`, and
  `enrollments`, with foreign keys enabled and the expected unique enrollment
  constraint. Add `test_upgrade_legacy_database_preserves_data` using a fixture
  with the current legacy tables but no `users.role`; assert the existing user,
  course, section, and enrollment survive and the role becomes `student`.

- [ ] **Step 2: Run migration tests and verify failure**

  Run: `.venv/bin/python -m pytest tests/integration/test_migrations.py -v`

  Expected: failure because the migration runner and SQL files do not exist.

- [ ] **Step 3: Implement connection and migration runner**

  Implement `open_connection` with `sqlite3.Row`, `PRAGMA foreign_keys = ON`,
  and explicit timeout. Implement `upgrade_database` to create the migration
  ledger, detect a fresh database versus the known legacy schema, preserve
  legacy data while adding the missing role column, and apply ordered SQL files
  exactly once in a transaction. Unsupported schema shapes must raise a clear
  migration error instead of being reset.

- [ ] **Step 4: Write the initial schema migration**

  Create `001_initial_schema.sql` with the current users, courses, sections, and
  enrollments entities, including role, foreign keys, the one-enrollment-per-
  user/course unique constraint, and all profile fields currently represented
  in `app.py`. Do not insert demo rows in a migration.

- [ ] **Step 5: Write indexes and integrity migration**

  Create `002_indexes_and_integrity.sql` with indexes for enrollment lookups,
  section/course lookups, and case-insensitive email uniqueness if the chosen
  SQLite expression/index strategy supports it without changing existing data.
  If an existing database cannot accept an index due to duplicate data, fail
  with a diagnostic rather than deleting or merging records.

- [ ] **Step 6: Add Flask request database lifecycle**

  Implement `vatem.web.database.init_app(app)`, `get_db()`, and teardown
  handling. The request connection must use the configured `DATABASE_PATH` and
  must not run migrations or seed data implicitly. Register the lifecycle from
  `create_app`.

- [ ] **Step 7: Add explicit demo seeding and CLI commands**

  Implement `seed_demo_data(connection, password)` using the course/section
  fixture values from the existing application, but require the password from
  the CLI and make repeated seeding safe. Register `db-upgrade` and
  `seed-demo`; the latter must call `upgrade_database` only when explicitly
  invoked and must never run during app import.

- [ ] **Step 8: Add seed tests and run the integration suite**

  Add `test_seed_demo_data_is_explicit_and_repeatable` and assert that the demo
  password is stored as a Werkzeug hash rather than plaintext. Run:
  `.venv/bin/python -m pytest tests/integration/test_migrations.py tests/integration/test_seed.py -v`

  Expected: all migration/seed tests pass, including the legacy data-preserving
  path.

- [ ] **Step 9: Create a checkpoint**

  If Git history is available, commit with
  `feat: add explicit sqlite migrations and seed commands`; otherwise record a
  local checkpoint.

## Task 3: Pure Domain Model and Enrollment Rules

**Files:**

- Create: `vatem/domain/__init__.py`
- Create: `vatem/domain/entities.py`
- Create: `vatem/domain/enrollment.py`
- Create: `vatem/domain/validation.py`
- Create: `vatem/domain/errors.py`
- Create: `tests/unit/test_enrollment_rules.py`
- Create: `tests/unit/test_validation.py`

**Interfaces:**

- `Section` frozen dataclass with `id`, `course_code`, `label`, `days`,
  `start`, `end`, `capacity`, `base_taken`, and `live_taken` fields plus
  `taken` and `available_slots` properties.
- `sections_overlap(left: Section, right: Section) -> bool`
- `evaluate_enrollment(candidate: Section, enrolled: Sequence[Section]) -> EnrollmentDecision`
- `normalize_email(value: str) -> str`
- `validate_registration(input: RegistrationInput) -> ValidationResult`

- [ ] **Step 1: Write failing domain-rule tests**

  Add tests named `test_adjacent_sections_do_not_overlap`,
  `test_shared_time_and_day_is_a_conflict`,
  `test_last_available_slot_is_allowed`,
  `test_full_section_is_rejected`,
  `test_same_course_is_rejected_even_when_schedule_differs`,
  and `test_missing_or_empty_schedule_is_rejected`. Assert stable decision
  codes and the conflicting course code where applicable.

- [ ] **Step 2: Run domain tests and verify failure**

  Run: `.venv/bin/python -m pytest tests/unit/test_enrollment_rules.py -v`

  Expected: collection failure because domain entities and rule functions do
  not exist.

- [ ] **Step 3: Implement schedule value handling and entities**

  Implement immutable `Section`/`Course`/`User` records using standard-library
  dataclasses. Parse `HH:MM` values into `datetime.time` at the domain boundary;
  preserve days as normalized tuples. Compute `taken` as `base_taken + live_taken`
  and clamp available slots at zero.

- [ ] **Step 4: Implement enrollment policy**

  Implement `sections_overlap` so only shared days and strictly overlapping
  intervals conflict. Implement `evaluate_enrollment` with decision codes for
  `missing`, `duplicate_course`, `full`, `schedule_conflict`, and `allowed`.
  The function must not access Flask, sessions, SQLite, or global state.

- [ ] **Step 5: Add validation tests and implementation**

  Add `test_email_normalization_is_case_insensitive`,
  `test_registration_rejects_invalid_phone_and_weak_password`, and
  `test_registration_accepts_valid_input`. Implement typed registration input
  and validation results without raising Flask-specific exceptions.

- [ ] **Step 6: Run pure tests and import-boundary checks**

  Run: `.venv/bin/python -m pytest tests/unit -v` and
  `.venv/bin/python -c "import pathlib; files=pathlib.Path('vatem/domain').rglob('*.py'); assert all('flask' not in p.read_text().lower() and 'sqlite3' not in p.read_text().lower() for p in files)"`

  Expected: all domain/validation tests pass and the boundary command exits
  successfully.

- [ ] **Step 7: Create a checkpoint**

  If Git history is available, commit with
  `feat: isolate enrollment domain rules`; otherwise record a local checkpoint.

## Task 4: Explicit SQLite Repositories and Transaction Boundary

**Files:**

- Create: `vatem/repositories/__init__.py`
- Create: `vatem/repositories/protocols.py`
- Create: `vatem/repositories/users.py`
- Create: `vatem/repositories/catalog.py`
- Create: `vatem/repositories/enrollments.py`
- Create: `vatem/repositories/admin.py`
- Create: `vatem/db/transactions.py`
- Create: `tests/integration/test_repositories.py`
- Modify: `vatem/db/connection.py`

**Interfaces:**

- Repository constructors accept `connection: sqlite3.Connection`; no repository
  reaches into Flask `g`.
- `UserRepository.get_by_id(user_id: int) -> User | None`
- `UserRepository.get_by_email(email: str) -> User | None`
- `UserRepository.create_student(input: RegistrationInput, password_hash: str) -> User`
- `CatalogRepository.list_courses() -> list[Course]`
- `CatalogRepository.get_section(section_id: int) -> Section | None`
- `CatalogRepository.list_sections_for_course(course_code: str) -> list[Section]`
- `EnrollmentRepository.list_for_user(user_id: int) -> list[Section]`
- `EnrollmentRepository.add(user_id: int, section_id: int, course_code: str) -> Enrollment`
- `EnrollmentRepository.delete_by_course(user_id: int, course_code: str) -> bool`
- `AdminRepository.list_students(search: str) -> list[User]`
- `transaction(connection: sqlite3.Connection) -> ContextManager[sqlite3.Connection]`

- [ ] **Step 1: Write failing repository integration tests**

  Add tests for user lookup by normalized email, catalog/section mapping,
  persisted enrollment retrieval, unique enrollment constraint behavior, and
  admin student search. Use a temporary migrated database and assert dataclass
  values rather than raw `sqlite3.Row` objects.

- [ ] **Step 2: Run repository tests and verify failure**

  Run: `.venv/bin/python -m pytest tests/integration/test_repositories.py -v`

  Expected: import or attribute failures because repository classes do not yet
  exist.

- [ ] **Step 3: Implement repository protocols and row mappers**

  Define only the protocols required by services and implement explicit row
  mapping helpers. Keep SQL statements in repository modules; use parameterized
  queries for all values and whitelist any dynamic column selection.

- [ ] **Step 4: Implement user/catalog/enrollment/admin repositories**

  Implement the interfaces above and the current schema’s joins for course
  catalog, section occupancy, enrollment lists, profile updates, student
  management, and admin enrollment removal. Repositories return domain records
  or explicit projections, never templates or Flask responses.

- [ ] **Step 5: Implement the transaction context**

  Implement `transaction(connection)` with `BEGIN IMMEDIATE`, commit on normal
  exit, and rollback on exception. Use this boundary for enrollment writes and
  destructive admin operations so the capacity check and insert share one
  transaction.

- [ ] **Step 6: Run repository/integrity tests and lint**

  Run: `.venv/bin/python -m pytest tests/integration/test_repositories.py -v`
  and `.venv/bin/ruff check vatem/repositories vatem/db tests/integration`

  Expected: all repository tests pass and no SQL appears in route modules.

- [ ] **Step 7: Create a checkpoint**

  If Git history is available, commit with
  `feat: add explicit sqlite repositories and transactions`; otherwise record
  a local checkpoint.

## Task 5: Application Services and Use-Case Tests

**Files:**

- Create: `vatem/services/__init__.py`
- Create: `vatem/services/auth.py`
- Create: `vatem/services/catalog.py`
- Create: `vatem/services/enrollment.py`
- Create: `vatem/services/profile.py`
- Create: `vatem/services/admin.py`
- Create: `tests/integration/test_services.py`
- Create: `tests/unit/test_services_with_fakes.py`

**Interfaces:**

- `AuthService.register_student(input: RegistrationInput) -> User`
- `AuthService.authenticate(email: str, password: str) -> User | None`
- `CatalogService.catalog_for(user_id: int) -> list[CatalogCourse]`
- `EnrollmentService.enroll(user_id: int, section_id: int) -> EnrollmentResult`
- `EnrollmentService.drop(user_id: int, course_code: str) -> bool`
- `ProfileService.update(user_id: int, changes: ProfileChanges) -> User`
- `AdminService.update_student(admin_id: int, student_id: int, changes: StudentChanges) -> User`
- `AdminService.delete_student(admin_id: int, student_id: int) -> bool`
- `AdminService.delete_enrollment(admin_id: int, enrollment_id: int) -> bool`
- `EnrollmentResult` exposes stable `code`, `course_code`, and optional
  `conflicting_course_code` fields; web code creates user-facing copy.

- [ ] **Step 1: Write failing service tests with repository fakes**

  Add unit tests for registration/authentication, catalog projection, and
  service-level authorization decisions. Add enrollment tests for allowed
  enrollment, duplicate course, full section, conflict, missing section,
  atomic last-seat success, and rollback when the insert fails.

- [ ] **Step 2: Run service tests and verify failure**

  Run: `.venv/bin/python -m pytest tests/unit/test_services_with_fakes.py -v`

  Expected: collection failure because service classes and result types do not
  exist.

- [ ] **Step 3: Implement authentication and profile services**

  Use Werkzeug password hashing/checking in `AuthService`, normalize emails at
  the service boundary, preserve the current profile fields, and translate
  uniqueness/validation failures into documented service errors.

- [ ] **Step 4: Implement catalog and enrollment services**

  `CatalogService` composes repository projections for the student view.
  `EnrollmentService.enroll` must open `transaction(connection)`, load the
  candidate and enrolled sections, call `evaluate_enrollment`, insert only on
  `allowed`, and return a stable result code. `drop` must be idempotent and
  scoped to the requesting student.

- [ ] **Step 5: Implement admin service and destructive-operation rules**

  Require an admin identity for every admin service method. Student deletion
  must remove enrollment rows and then the student row in one transaction, must
  reject a non-student target, and must leave admin users untouched. Enrollment
  removal must be scoped to the requested enrollment record.

- [ ] **Step 6: Run unit and integration service tests**

  Run: `.venv/bin/python -m pytest tests/unit/test_services_with_fakes.py tests/integration/test_services.py -v`

  Expected: all service tests pass, including last-seat, full-section,
  rollback, authorization, and admin deletion cases.

- [ ] **Step 7: Create a checkpoint**

  If Git history is available, commit with
  `feat: add application services for enrollment and administration`; otherwise
  record a local checkpoint.

## Task 6: Flask Web Adapters, CSRF, and Workflow Tests

**Files:**

- Create: `vatem/web/__init__.py`
- Create: `vatem/web/auth.py`
- Create: `vatem/web/student.py`
- Create: `vatem/web/admin.py`
- Create: `vatem/web/auth_helpers.py`
- Create: `vatem/web/errors.py`
- Move/modify: `templates/` to `vatem/web/templates/`
- Move/modify: `static/style.css` to `vatem/web/static/style.css`
- Create: `tests/system/test_auth_workflows.py`
- Create: `tests/system/test_student_workflows.py`
- Create: `tests/system/test_admin_workflows.py`
- Modify: `vatem/__init__.py`
- Modify: `requirements.txt`

**Interfaces:**

- `auth_bp`, `student_bp`, and `admin_bp` are Flask `Blueprint` instances.
- `load_current_user() -> User | None`, `login_required`, and `admin_required`
  are web-only helpers.
- `CSRFProtect` is initialized from the app factory and can be disabled only
  for explicit testing configuration.

- [ ] **Step 1: Add failing system workflow tests**

  Add Flask test-client tests for unauthenticated redirect, registration and
  login, protected student access, enrollment success/conflict/full-section,
  profile update, logout, admin-only access, student deletion, and enrollment
  removal. Include `test_post_without_csrf_token_is_rejected` and
  `test_admin_student_delete_does_not_delete_admin`.

- [ ] **Step 2: Run system tests and verify failure**

  Run: `.venv/bin/python -m pytest tests/system -v`

  Expected: collection or 404/attribute failures because the blueprints and
  route adapters do not exist yet.

- [ ] **Step 3: Implement web authentication and security helpers**

  Implement `auth_helpers.py` with a request loader that reads only the current
  session identity, `login_required`, and `admin_required`. Register CSRF
  protection in `create_app`, add tokens to every mutating HTML form, and map
  invalid tokens to a safe 400 response. Do not expose demo credentials in the
  login template.

- [ ] **Step 4: Implement auth blueprint**

  Implement `/login`, `/signup`, and `/logout` using `AuthService`, preserving
  only the core workflow. Validation errors must render safe field-level data;
  successful login stores the user id in the session and redirects according to
  role.

- [ ] **Step 5: Implement student blueprint**

  Implement the dashboard/catalog, course detail/selection, enroll/drop, and
  profile endpoints using `CatalogService`, `EnrollmentService`, and
  `ProfileService`. Keep route handlers free of SQL and commits; translate
  service result codes to templates/redirects/statuses.

- [ ] **Step 6: Implement admin blueprint**

  Implement protected dashboard, student search/update/delete, enrollment
  listing/removal, course listing, and read-only schema overview using
  `AdminService` and read-only repository queries. The student delete endpoint
  must enforce the service-level student-role check.

- [ ] **Step 7: Move templates/static and add minimal view adapters**

  Move the existing Jinja assets under the web package, remove hardcoded demo
  passwords, add CSRF fields to all POST forms, and adapt only the data names
  required by the new services. Visual fidelity is not an acceptance
  criterion; all pages must render under the app factory.

- [ ] **Step 8: Run system tests, lint, and route smoke checks**

  Run: `.venv/bin/python -m pytest tests/system -v`,
  `.venv/bin/ruff check vatem tests`, and
  `.venv/bin/python -m flask --app app routes`

  Expected: all system workflows pass, Ruff is clean, and the route list shows
  auth, student, and admin blueprints without duplicate legacy endpoints.

- [ ] **Step 9: Create a checkpoint**

  If Git history is available, commit with
  `feat: route workflows through flask blueprints`; otherwise record a local
  checkpoint.

## Task 7: CLI/Admin Setup Cleanup and Regression Coverage

**Files:**

- Modify: `create_admin.py`
- Modify: `ADMIN_SETUP.txt` or replace with `docs/DEVELOPMENT.md`
- Create: `tests/system/test_cli.py`
- Modify: `vatem/db/cli.py`
- Modify: `vatem/services/admin.py`

**Interfaces:**

- `AdminService.create_or_promote_admin(email: str, password: str, first_name: str, last_name: str) -> User`
- `flask --app app create-admin --email EMAIL` prompts for a password and
  optional name fields without exposing the password in command history.

- [ ] **Step 1: Add failing CLI tests**

  Test creating a new admin, promoting an existing account, rejecting a short
  password, preserving a student’s enrollment rows when promoting them, and
  refusing to run when migrations have not been applied.

- [ ] **Step 2: Run CLI tests and verify failure**

  Run: `.venv/bin/python -m pytest tests/system/test_cli.py -v`

  Expected: command-not-found or service failures because the new CLI path is
  not registered.

- [ ] **Step 3: Implement the admin CLI through the service layer**

  Move password validation and promotion/create logic out of the standalone
  script. Keep `create_admin.py` as a thin compatibility wrapper that invokes
  the configured Flask CLI/application service; do not duplicate schema logic.

- [ ] **Step 4: Update setup documentation and run CLI tests**

  Replace copy-and-replace instructions with backup, migration, seed, and admin
  creation commands. Run the CLI test module and assert actual database state.

- [ ] **Step 5: Create a checkpoint**

  If Git history is available, commit with
  `refactor: route admin setup through application services`; otherwise record a
  local checkpoint.

## Task 8: Documentation, Full Verification, and Architecture Audit

**Files:**

- Create: `README.md`
- Create: `docs/ARCHITECTURE.md`
- Create: `docs/DEVELOPMENT.md`
- Create: `docs/DATA_MODEL.md`
- Modify: `ARCHITECTURE_REFACTOR_PLAN.md`
- Modify: `pyproject.toml`

**Interfaces:**

- Documented setup must work from a clean checkout with Python 3.11+:
  `python3 -m venv .venv`, `.venv/bin/python -m pip install --upgrade pip`,
  `.venv/bin/python -m pip install -r requirements.txt`.
- Documented test commands must include unit, integration, system, coverage,
  and lint checks.

- [ ] **Step 1: Write documentation accuracy checks**

  Add a lightweight documentation verification checklist/script that checks
  referenced paths exist, README commands use `.venv/bin/python`, and required
  docs are present. Do not assert claims such as coverage percentages without
  reading actual command output.

- [ ] **Step 2: Write README and development documentation**

  Document project purpose, implemented capabilities, technology stack,
  structure, prerequisites, environment variables, database migration/seed
  workflow, local run command, test/lint/coverage commands, development rules,
  limitations, and admin setup. State that the deployment target is local or
  internal and that SQLite concurrency is intentionally bounded.

- [ ] **Step 3: Write architecture and data-model documentation**

  `docs/ARCHITECTURE.md` must show actual dependency direction, request flow,
  enrollment transaction flow, error handling, and module responsibilities.
  `docs/DATA_MODEL.md` must describe users/roles, courses/sections,
  enrollments, constraints, indexes, deletion behavior, and legacy migration
  handling with Mermaid diagrams where useful.

- [ ] **Step 4: Run the complete verification suite**

  Run all of the following from the repository root:

  ```text
  .venv/bin/python -m pytest
  .venv/bin/python -m pytest --cov=vatem --cov-report=term-missing
  .venv/bin/ruff check .
  .venv/bin/python -m flask --app app routes
  ```

  Expected: tests, coverage command, lint, and route listing complete without
  errors. Record exact output and any remaining coverage gaps; do not claim
  success for a command that was skipped.

- [ ] **Step 5: Perform the architecture audit**

  Use `rg`/static inspection to verify no import-time database initialization,
  no raw SQL in `vatem/web`, no Flask/SQLite imports in `vatem/domain`, no
  hardcoded production secret or demo password in templates, and no stale
  `test_flows.py` execution path. Verify the package tree against the approved
  architecture document.

- [ ] **Step 6: Update the authoritative plan and completion report**

  Change the plan status to implemented only if all acceptance criteria are
  satisfied. Add actual test/lint/coverage results, deviations, limitations,
  manual migration requirements, and any deferred work to
  `ARCHITECTURE_REFACTOR_PLAN.md`.

- [ ] **Step 7: Create a final checkpoint**

  If Git history is available, commit with
  `docs: document modular enrollment architecture`; otherwise leave the
  verified working tree intact and report that no Git commit was possible.

## Plan Self-Review

- **Spec coverage:** Tasks 1–2 cover reproducibility, app factory, startup
  safety, migrations, seed behavior, and configuration; Tasks 3–5 cover domain
  modeling, services, persistence, transactions, and edge cases; Task 6 covers
  web adapters, authorization, CSRF, and system workflows; Tasks 7–8 cover CLI,
  documentation, final verification, and plan synchronization.
- **Step scan:** Every task has a failing-test or verification step, a concrete
  implementation interface, and an independently runnable check.
- **Type consistency:** `create_app`, `Settings`, `Section`, repository methods,
  service methods, and `EnrollmentResult` signatures are defined before later
  tasks consume them.
- **Review focus coverage:** Import side effects are pinned in Task 1; legacy
  migration in Task 2; capacity/serialization and admin deletion in Tasks 4–5;
  CSRF and production secret behavior in Task 6.
- **Proportion:** The plan defines interfaces, test names, file ownership, and
  verification commands without prescribing implementation bodies beyond the
  decisions required by the approved design.

