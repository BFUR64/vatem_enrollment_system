# VATEM Enrollment Architecture Refactor Plan

Status: Implemented — frontend, role separation, and instructor workflow verified 2026-11-26; native execution in supplied workspace (no Git repository)

## Executive Summary

VATEM Enrollment is a small server-rendered Flask application backed by
SQLite. Its current implementation is functional enough to demonstrate a
student enrollment workflow, but `app.py` is simultaneously the application
entry point, database bootstrapper, SQL access layer, domain-rule engine,
authentication layer, admin service, and HTTP controller. The only automated
verification is a module-level smoke script, and the repository has no
reproducible development environment or technical documentation.

This refactor will keep Python, Flask, SQLite, and server-rendered HTML, but
will turn the application into an explicit modular monolith. The target will
use an application factory, blueprints, configuration objects, a domain layer
with no Flask or SQLite imports, application services for use cases, explicit
SQLite repositories, versioned SQL migrations, and a layered test suite. The
existing visual design, route layout, and response wording are not treated as
contracts; the core enrollment concepts remain the basis for the new system.

The expected result is a smaller set of understandable boundaries rather than
a framework-heavy rewrite. The domain rules should be testable without HTTP
or a database, persistence should be replaceable at the service boundary, and
application startup should have no implicit schema mutation or demo-data side
effects.

## Intent and Success Definition

The intent is to make the project straightforward for another Python
developer to install, run, test, extend, and reason about.

Success means:

- A fresh Python environment can install all prerequisites from repository
  metadata and run the application and test suite.
- The application can be created for development, testing, and production
  configuration without importing global runtime state.
- Enrollment rules are expressed and tested in domain/application code rather
  than embedded in route handlers or templates.
- Database schema changes are explicit, ordered, and repeatable.
- HTTP handlers coordinate requests and responses but do not contain raw SQL
  or business policy.
- Unit, integration, and system-level tests cover the important successful and
  failure paths.
- README and architecture documentation describe the implementation that
  actually exists.

## Scope

### Goals

- Restructure the monolithic Flask module into explicit packages and layers.
- Preserve the application's core concepts: accounts, roles, courses,
  sections, schedules, enrollment, profile data, and admin management.
- Make the current enrollment rules explicit: one enrollment per course,
  capacity checks, schedule conflict checks, and protected admin operations.
- Establish a reproducible local setup with a virtual environment, declared
  dependencies, configuration reference, and verified commands.
- Replace startup-time database creation and seeding with migrations and
  explicit development/test setup commands.
- Add meaningful automated tests at domain, persistence/service, and HTTP
  workflow levels.
- Produce accurate `README.md`, `docs/ARCHITECTURE.md`, and development/test
  documentation.

### Non-goals

- A pixel-perfect preservation of the existing interface.
- A separate frontend application or public API unless a later requirement
  establishes one.
- Microservices, distributed deployment, asynchronous job processing, or
  other infrastructure not justified by this application's size.
- A full redesign of university policy, grading, billing, waitlists, or
  registrar integrations.
- Preserving every current route, flash message, or template implementation.

### Anti-goals

- Moving functions into more files without establishing ownership and
  dependency rules.
- Introducing an ORM, dependency-injection framework, or other abstraction
  solely because it is fashionable.
- Treating passing smoke tests as proof that persistence, security, and domain
  behavior are correct.
- Silently deleting or resetting an existing database during setup.

## Constraints and Assumptions

- Python and Flask remain the application platform.
- SQLite remains the default and the only required production-like datastore
  for this assignment.
- The application remains a single deployable process.
- The current repository contains no `README.md`, `docs/` directory, package
  metadata, migration system, or test runner configuration.
- The current environment has Python 3.14.4 but does not have `pip` available
  in the system interpreter and does not currently have Flask installed. The
  implementation will create a virtual environment and install prerequisites
  there rather than modifying the system interpreter.
- Existing local database files, if a developer has them outside this
  repository snapshot, must not be destroyed. The migration strategy must
  either upgrade them safely or explain the manual backup/upgrade path.
- The current visual interface may be simplified or replaced, but the
  application will keep a minimal usable server-rendered interface so that
  system workflows remain verifiable.

### Confirmed decisions

The following decisions were confirmed after the builder review:

- Migration support targets the current known SQLite schema and preservation
  of existing data after a required backup. Unknown historical variants may
  require a documented manual upgrade step.
- The deployment target is local or internal use. The application will have
  secure defaults and no unsafe debug/secret behavior, but this refactor does
  not target internet-scale abuse prevention or distributed deployment.
- Core enrollment semantics remain: a student may have one section per course;
  `base_taken` is the baseline count and live enrollments are added to it for
  capacity; adjacent time slots do not conflict; and ordinary single-process
  SQLite concurrency is sufficient.
- Administrator creation and promotion remain CLI operations. Administrators
  manage students and enrollments. Deleting a student removes their enrollment
  rows, and an audit-history subsystem is out of scope.
- Existing profile fields and Werkzeug password hashes remain compatible.
  Email addresses are treated case-insensitively. Existing browser sessions
  do not need to survive the refactor.

## Existing Architecture

### Repository structure

The repository currently consists of:

- `app.py`: a 710-line Flask module containing application setup, schema and
  seed data, direct SQLite access, domain helpers, authentication, student
  routes, and admin routes.
- `create_admin.py`: a standalone script that opens the database directly and
  duplicates schema-upgrade and user-management logic.
- `test_flows.py`: a module-level smoke script that mutates global application
  state and uses assertions while executing immediately on import/run.
- `templates/`: server-rendered student and admin pages.
- `static/style.css`: shared student/admin styling.
- `requirements.txt`: only `Flask>=3.0`.
- `ADMIN_SETUP.txt`: operational notes for an earlier admin-panel setup.

### Current execution and data flow

Importing `app.py` constructs the Flask app and immediately calls `init_db()`
(`app.py:18-20`, `app.py:126-149`, `app.py:708`). That function creates the
schema, conditionally alters the `users` table, inserts catalog/demo data, and
commits. Each request obtains a global SQLite connection through Flask's `g`
object (`app.py:111-124`).

Route handlers query and mutate the database directly. Catalog and section
queries, enrollment conflict rules, and timetable projections live beside
request handlers (`app.py:154-261`). Authentication is implemented through a
module-level `before_request` hook, session values, and decorators
(`app.py:272-310`). Student and admin endpoints are all defined in the same
module (`app.py:316-705`).

The current workflow is therefore:

```mermaid
flowchart LR
    Browser --> FlaskApp[Global Flask app in app.py]
    FlaskApp --> Routes[Student and admin route functions]
    Routes --> Helpers[SQL helpers and enrollment helpers]
    Helpers --> G[Flask g connection]
    G --> SQLite[(SQLite database)]
    Routes --> Templates[Jinja templates]
    Import[Import app.py] --> Init[init_db side effect]
    Init --> SQLite
```

### Baseline verification

The existing test command is documented as `python test_flows.py`, but the
current environment has no system `python` executable. Running the equivalent
under `python3` in an isolated temporary copy fails during import because
Flask is not installed. No test pass, coverage result, or build result is
claimed at this stage.

## Architectural Findings

### ARCH-001 — Monolithic module owns unrelated responsibilities

- **Severity:** High
- **Evidence:** `app.py` contains app creation, database lifecycle, schema
  bootstrap, query composition, enrollment policy, authentication, profile
  mutation, and admin operations across the full module.
- **Impact:** A change to a business rule, schema, or route requires editing
  the same high-risk module. Components cannot be tested independently without
  importing Flask and triggering database setup.
- **Resolution:** Establish `domain`, `services`, `repositories`, `db`, and
  `web` packages with one-way dependencies.

### ARCH-002 — Import-time database mutation and implicit demo data

- **Severity:** High
- **Evidence:** `init_db()` runs at module import (`app.py:708`) and creates
  tables, conditionally alters the schema, inserts courses/sections, and adds a
  demo account (`app.py:126-149`).
- **Impact:** Importing the module is not safe, tests can affect the wrong
  database, deployment startup can mutate production schema, and seed data is
  indistinguishable from normal initialization.
- **Resolution:** Use explicit migration commands and an explicit seed command;
  the app factory only opens configured infrastructure.

### ARCH-003 — Persistence and domain policy are coupled to Flask globals

- **Severity:** High
- **Evidence:** `catalog`, `enrolled_sections`, `try_enroll`, and profile logic
  call `get_db()` and read/write `session` directly (`app.py:186-261`,
  `app.py:558-586`).
- **Impact:** Core rules cannot be tested as pure behavior. Replacing SQLite,
  running a service outside a request, or controlling transactions is awkward.
- **Resolution:** Domain policies accept explicit values; application services
  receive repositories and a transaction context; web code translates service
  results into sessions, redirects, and templates.

### ARCH-004 — Database evolution is ad hoc

- **Severity:** High
- **Evidence:** The only upgrade path is a conditional `ALTER TABLE` for the
  role column in `init_db()` (`app.py:129-132`), duplicated in
  `create_admin.py:21-25`.
- **Impact:** Schema history is not tracked, upgrades are not composable, and
  different entry points can disagree about the database shape.
- **Resolution:** Add ordered SQL migrations recorded in a
  `schema_migrations` table, with a single migration runner and documented
  upgrade/backup behavior.

### ARCH-005 — Verification is a single fragile smoke script

- **Severity:** High
- **Evidence:** `test_flows.py` changes `DB_PATH`, calls `init_db()`, creates a
  client, and executes all assertions at module scope. It contains no isolated
  fixtures, unit tests, persistence tests, coverage configuration, or static
  analysis configuration.
- **Impact:** Failures are hard to localize; domain edge cases and repository
  behavior are mostly untested; importing the test module has side effects.
- **Resolution:** Use pytest with separate unit, integration, and system test
  suites and deterministic temporary databases.

### ARCH-006 — Configuration and startup safety are weak

- **Severity:** High
- **Evidence:** `SECRET_KEY` defaults to `dev-only-change-me` and the module
  runs `app.run(debug=True)` (`app.py:19`, `app.py:710`). The database path is
  derived from the source file and cannot be configured without mutating a
  module global.
- **Impact:** Deployments can accidentally use an insecure secret or debug
  mode, and tests require global mutation.
- **Resolution:** Add typed configuration loaded by the app factory. Require a
  non-default secret outside testing, make the database path explicit, and
  keep debug behavior in development configuration only.

### ARCH-007 — Mutating forms lack an explicit CSRF boundary

- **Severity:** Medium
- **Evidence:** POST forms in templates do not include CSRF tokens, and the
  application has no CSRF validation layer.
- **Impact:** Browser-authenticated state changes are vulnerable to
  cross-site request forgery if deployed beyond a trusted local prototype.
- **Resolution:** Add CSRF protection for server-rendered mutating forms and
  cover missing/invalid tokens in system tests. Keep the mechanism at the web
  boundary rather than in domain code.

### ARCH-008 — Security-sensitive and operational behavior is exposed in source

- **Severity:** Medium
- **Evidence:** Demo credentials are shown in `app.py`, `templates/login.html`,
  and `test_flows.py`; admin setup directly resets passwords; there is no
  documented production configuration.
- **Impact:** Demo conveniences can leak into deployed environments and make
  operational expectations unclear.
- **Resolution:** Move demo creation to an explicit development seed/fixture,
  remove credentials from the production login page, centralize admin account
  management, and document secret/configuration handling.

### ARCH-009 — Transaction and integrity behavior is implicit

- **Severity:** Medium
- **Evidence:** Enrollment and admin operations call `commit()` inline in
  route-adjacent functions (`app.py:253-260`, `app.py:547-555`,
  `app.py:653-680`). Foreign keys are enabled per connection, but schema
  ownership, deletion policy, indexes, and concurrent enrollment behavior are
  not documented.
- **Impact:** Partial updates and race conditions are difficult to reason
  about, especially when workflows grow beyond the demo.
- **Resolution:** Define transaction ownership in application services, add
  explicit foreign keys/indexes and deletion behavior in migrations, and make
  capacity enforcement atomic within SQLite's transaction model. The supported
  concurrency target is ordinary single-process SQLite use, not a distributed
  enrollment race across multiple application instances.

### ARCH-010 — Repeated presentation and validation concerns are scattered

- **Severity:** Medium
- **Evidence:** Signup, profile, and admin forms each perform their own string
  normalization and validation (`app.py:337-375`, `app.py:558-650`). Templates
  also contain workflow-specific status decisions.
- **Impact:** Rules drift and invalid states can enter through one path while
  being rejected by another.
- **Resolution:** Introduce explicit input schemas/validators and view models;
  keep presentation formatting out of persistence and domain entities.

## Approaches Considered

### Chosen: Explicit modular monolith with direct SQLite repositories

The application remains one Flask process, but its dependency direction is
made explicit. Domain rules use standard-library types and have no Flask or
SQLite imports. Application services coordinate use cases and transactions.
Repositories own SQL and map database rows into domain/data objects. Flask
blueprints adapt HTTP requests to services and render responses.

This is the best fit because the application has a small schema and no
evidence that an ORM is needed. It keeps SQL visible, limits dependencies,
and makes the business rules easy to test.

### Considered: ORM-centered modular monolith

SQLAlchemy plus Alembic/Flask-Migrate would provide a mature model and
migration ecosystem. It would be a reasonable choice if the data model were
expected to expand rapidly or multiple database engines were required. For
this repository it would add a second conceptual language—ORM behavior on top
of a four-table SQLite application—without solving the web/domain boundary by
itself. It is not selected.

### Rejected: API-first rewrite, separate frontend, or microservices

This would create additional deployment, authentication, serialization, and
testing surfaces while the current problems are local module ownership,
startup side effects, and missing verification. The current requirement does
not justify that complexity.

## Proposed Architecture

### Architectural style

The target is a layered modular monolith:

```mermaid
flowchart TD
    Web[Flask web layer\nblueprints, decorators, forms, templates]
    Services[Application services\nuse cases, transactions, authorization decisions]
    Domain[Domain layer\nentities, value objects, policies, domain errors]
    Repositories[Repository interfaces and SQLite implementations]
    DB[Database infrastructure\nconnection, migrations, seed commands]
    SQLite[(SQLite)]
    Config[Configuration]

    Web --> Services
    Web --> Config
    Services --> Domain
    Services --> Repositories
    Repositories --> DB
    DB --> SQLite
    Web -. view models .-> Domain
    Config --> DB
```

The dependency rule is inward and explicit:

- `domain` imports only the Python standard library.
- `services` may import `domain` and repository protocols, but not Flask,
  Jinja, or raw SQLite APIs.
- `repositories` may import `domain` and database infrastructure.
- `web` may import services, domain result/error types, and Flask.
- `db` owns connection setup, migrations, and SQLite-specific details.
- Templates receive view models or dictionaries prepared by web/application
  code; they do not query the database.

### Domain responsibilities

The domain layer will contain:

- `User`, `Course`, `Section`, and `Enrollment` data representations where
  they improve clarity.
- Schedule/time value handling and overlap calculation.
- Enrollment policy: one course per student, capacity, and schedule conflict.
- Domain errors/results for invalid enrollment attempts.
- Input normalization/validation rules that are independent of HTTP.

The domain must not know about Flask sessions, redirects, SQL rows, Jinja, or
flash messages.

### Application service responsibilities

Services will expose named use cases such as:

- Register a student and create a profile.
- Authenticate a user and return an authenticated identity.
- List a student's course catalog and schedule.
- Enroll in a section using an atomic transaction.
- Drop an enrollment.
- Update a student profile.
- List/update/delete students and enrollments for authorized admins.
- Create or promote an administrator through the CLI service.

Services own transaction boundaries and convert repository/domain failures into
stable application outcomes. They do not render templates or read request
objects.

### Repository responsibilities

Repositories will own SQL statements and row mapping for users, courses,
sections, enrollments, and reporting queries. They will receive an explicit
connection or unit-of-work object rather than reaching into Flask's `g`.

The initial implementation will use concrete SQLite repositories plus small
protocols/interfaces where a service needs substitution in unit tests. It will
not create a generic repository abstraction for every table.

### Web responsibilities

The web package will contain separate blueprints for authentication, student
workflows, and administration. Route handlers will:

1. Parse and validate request inputs at the boundary.
2. Obtain the current identity from a web authentication helper.
3. Call one application service use case.
4. Translate the result into a template, redirect, HTTP status, or flash
   message.

Authorization decorators and CSRF validation remain web concerns. Admin
authorization will be checked both at the route boundary and in service-level
use cases that could be called from another adapter.

### Database and migration responsibilities

The database package will provide:

- A configured connection factory with row mapping and foreign keys enabled.
- Request/app-context lifecycle integration, isolated from repositories.
- A migration runner backed by a `schema_migrations` table.
- Ordered SQL files for the initial schema and any compatibility changes.
- Explicit seed commands for development data; tests will seed fixtures
  directly rather than relying on import-time behavior.

Migrations will define primary keys, foreign keys, unique constraints, useful
indexes, and deletion behavior explicitly. Existing databases will be backed
up before upgrade; no command will silently replace a database file.

### Error handling

- Domain errors represent invalid business actions such as a schedule clash,
  a full section, or a duplicate course enrollment.
- Application services return typed outcomes or raise documented application
  exceptions for not-found, conflict, validation, and authorization cases.
- Web adapters map those outcomes to user-facing responses and appropriate
  HTTP statuses.
- Unexpected infrastructure exceptions are logged through the application
  logger and become a generic error response; raw SQL errors and secrets must
  not be shown to users.

### Configuration and prerequisites

The project will use a virtual environment and declared dependencies. The
documented setup will be:

```text
python3 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -r requirements.txt
```

`requirements.txt` will declare the runtime and development tools needed by
the repository, including Flask, pytest, coverage support, linting, and CSRF
support if the implementation uses that boundary library. Versions will be
pinned or constrained to the versions verified in the environment. The exact
commands will be tested before documentation is finalized.

Configuration will be environment-driven with documented values for:

- `SECRET_KEY` — required outside tests/development fallback.
- `DATABASE_PATH` — SQLite file path, defaulting to a local development path.
- `FLASK_DEBUG`/environment mode — controls development behavior only.
- Optional seed/admin inputs — supplied explicitly, never embedded in the
  production login page.

## Proposed Project Structure

```text
.
├── app.py                         # Thin executable compatibility entry point
├── create_admin.py                # Thin CLI wrapper around admin service
├── requirements.txt               # Verified runtime and development dependencies
├── pyproject.toml                 # Tool configuration and project metadata
├── ARCHITECTURE_REFACTOR_PLAN.md  # Authoritative refactor reference
├── README.md                      # Developer entry point
├── docs/
│   ├── ARCHITECTURE.md            # Implemented architecture and diagrams
│   ├── DEVELOPMENT.md             # Setup, commands, conventions
│   └── DATA_MODEL.md              # Tables, invariants, and migration notes
├── migrations/
│   ├── 001_initial_schema.sql
│   ├── 002_indexes_and_integrity.sql
│   └── 003_enrollment_consistency.sql
├── vatem/
│   ├── __init__.py                # create_app and extension/blueprint setup
│   ├── config.py                  # typed environment/config profiles
│   ├── domain/
│   │   ├── entities.py
│   │   ├── enrollment.py
│   │   ├── validation.py
│   │   └── errors.py
│   ├── services/
│   │   ├── auth.py
│   │   ├── catalog.py
│   │   ├── enrollment.py
│   │   ├── profile.py
│   │   └── admin.py
│   ├── repositories/
│   │   ├── users.py
│   │   ├── catalog.py
│   │   ├── enrollments.py
│   │   └── admin.py
│   ├── db/
│   │   ├── connection.py
│   │   ├── migrations.py
│   │   └── seed.py
│   └── web/
│       ├── auth.py
│       ├── student.py
│       ├── admin.py
│       ├── auth_helpers.py
│       ├── errors.py
│       ├── templates/
│       └── static/
└── tests/
    ├── conftest.py
    ├── unit/
    │   ├── test_enrollment_rules.py
    │   └── test_validation.py
    ├── integration/
    │   ├── test_repositories.py
    │   └── test_services.py
    └── system/
        ├── test_auth_workflows.py
        ├── test_student_workflows.py
        └── test_admin_workflows.py
```

The final structure may combine very small modules if doing so improves
cohesion, but every retained directory must have a defined responsibility.
Templates and static assets may initially be moved with minimal visual
changes; presentation polish is not part of the architecture acceptance gate.

## Refactoring Roadmap

### Phase 0 — Environment and baseline

- **Objectives:** Create a local virtual environment, install declared
  prerequisites, and establish executable commands.
- **Affected components:** `requirements.txt`, new `pyproject.toml`, test
  configuration.
- **Dependencies:** None.
- **Verification:** `python -m pytest`, coverage command, and lint command run
  from the virtual environment; baseline failures are recorded honestly.

### Phase 1 — Application factory and configuration

- **Objectives:** Introduce `vatem.create_app`, configuration profiles, and a
  thin `app.py` entry point. Remove import-time `init_db()`.
- **Affected components:** `app.py`, new `vatem/__init__.py`, `vatem/config.py`.
- **Dependencies:** Phase 0.
- **Verification:** Importing the package has no database side effects; test
  apps can use isolated database paths and secrets.

### Phase 2 — Database infrastructure and migrations

- **Objectives:** Extract connection lifecycle, create versioned migrations,
  define constraints/indexes, and add explicit migration/seed commands.
- **Affected components:** `vatem/db/`, `migrations/`, `scripts/`,
  `create_admin.py`.
- **Dependencies:** Phase 1.
- **Verification:** A fresh database migrates from zero; an existing compatible
  database upgrades without data loss after backup; unsupported historical
  variants have a documented manual path; seed is opt-in and idempotence is
  documented/tested.

### Phase 3 — Domain model and application services

- **Objectives:** Extract schedule/conflict rules, validation, enrollment
  policy, authentication, profile, catalog, and admin use cases.
- **Affected components:** `vatem/domain/`, `vatem/services/`, repository
  interfaces.
- **Dependencies:** Phases 1–2.
- **Verification:** Domain tests run without Flask or SQLite; service tests
  cover success, conflicts, capacity, duplicates, not-found, and transaction
  failures.

### Phase 4 — Explicit repositories and web adapters

- **Objectives:** Move SQL into repositories, split routes into blueprints,
  add authorization/CSRF/error adapters, and adapt templates to service view
  models.
- **Affected components:** `vatem/repositories/`, `vatem/web/`, templates,
  static assets.
- **Dependencies:** Phase 3.
- **Verification:** No raw SQL remains in route modules; authenticated student
  and admin workflows operate through the app factory and configured database.

### Phase 5 — Comprehensive automated tests

- **Objectives:** Replace `test_flows.py` with organized pytest suites and
  deterministic fixtures.
- **Affected components:** `tests/`, test configuration, fixture seed data.
- **Dependencies:** Phases 2–4.
- **Verification:** Unit, integration, and system commands pass independently;
  coverage is measured and meaningful gaps are documented.

### Phase 6 — Documentation and operational hardening

- **Objectives:** Write README, architecture, data model, development, and
  configuration documentation; remove stale instructions and unsafe demo
  exposure.
- **Affected components:** `README.md`, `docs/`, `ADMIN_SETUP.txt`, templates,
  configuration.
- **Dependencies:** Phases 1–5.
- **Verification:** Every documented command is run in a fresh virtual
  environment; links and paths match the final tree.

### Phase 7 — Final architecture audit

- **Objectives:** Compare implementation against this plan, check dependency
  direction, run all verification commands, and record deviations.
- **Affected components:** Entire repository.
- **Dependencies:** Phase 6.
- **Verification:** Acceptance criteria below are checked with command output
  and documented exceptions.

## Testing Strategy

### Unit tests

Pure unit tests will cover:

- Time parsing and schedule overlap boundaries.
- Enrollment conflict detection.
- Capacity and duplicate-course decisions.
- Registration/profile validation and normalization.
- Authorization decision helpers where they are independent of Flask.
- Domain error/result behavior.

These tests will not import the Flask app or use a real database.

### Integration tests

Integration tests will use temporary SQLite files and the real migration and
repository implementations to cover:

- Migration from an empty database.
- User, course, section, and enrollment queries.
- Unique/foreign-key constraints and deletion behavior.
- Service transactions and rollback behavior.
- Authentication password hashing and identity lookup.
- Admin updates and enrollment removal.

### System tests

Flask test-client workflows will cover:

- Registration, validation failures, login, logout, and protected routes.
- Student catalog, section selection, enrollment, duplicate prevention,
  schedule conflicts, full sections, and dropping a course.
- Profile updates and invalid duplicate email handling.
- Admin authorization and student/enrollment management.
- CSRF failures for mutating requests if CSRF protection is enabled.

These tests will assert meaningful status codes, redirects, persisted state,
and user-visible outcomes without depending on the current CSS or exact page
layout.

### Test commands

The final documentation will provide and verify commands equivalent to:

```text
.venv/bin/python -m pytest
.venv/bin/python -m pytest tests/unit
.venv/bin/python -m pytest tests/integration
.venv/bin/python -m pytest tests/system
.venv/bin/python -m pytest --cov=vatem --cov-report=term-missing
.venv/bin/ruff check .
```

No coverage percentage will be invented. The final report will include the
actual result and important untested areas.

## Documentation Strategy

- `README.md` will explain the project, capabilities, stack, structure,
  prerequisites, installation, configuration, database setup, run/test/lint
  commands, limitations, and links to deeper documentation.
- `docs/ARCHITECTURE.md` will describe the implemented layers, dependency
  rules, request/enrollment flows, error handling, and diagrams.
- `docs/DEVELOPMENT.md` will document the virtual environment, commands,
  contribution conventions, test fixtures, migration workflow, and debugging.
- `docs/DATA_MODEL.md` will document tables, relationships, invariants,
  indexes, and the migration/backup strategy.
- `ADMIN_SETUP.txt` will be replaced or updated so it no longer describes
  obsolete copy-and-replace behavior or direct schema editing.
- This plan will be updated with implementation status, deviations, and final
  verification results; it will remain in the repository.

## Risks and Trade-offs

- **Existing database compatibility:** The current project may have local
  `vatem.db` files with partial schema history. Migrations must inspect and
  upgrade known shapes, and setup documentation must require backups.
- **Behavior changes:** Because the current UI and behavior are not contracts,
  routes and messages may change. The core enrollment invariants will still be
  tested to avoid accidentally creating nonsensical enrollment states.
- **SQLite concurrency:** SQLite is appropriate for this project's scale but
  does not provide a path to high-write multi-process enrollment without later
  operational changes. Capacity enforcement will be transactionally safe for
  the supported deployment model and documented as a limitation.
- **Dependency installation:** The host Python lacks pip. The project must
  rely on `venv`/`ensurepip` availability or clearly document the one-time host
  prerequisite if the environment cannot bootstrap pip.
- **CSRF implementation:** Adding CSRF protection changes every mutating form
  and test fixture. The security benefit outweighs the small integration cost;
  the exact library/mechanism will be recorded with the final dependency set.
- **Scope creep:** UI redesign, API exposure, and additional registrar
  features are explicitly deferred so the architecture work can be completed
  and verified.

## Acceptance Criteria

The refactor is complete only when all applicable criteria are met and actual
verification output is recorded:

1. `ARCHITECTURE_REFACTOR_PLAN.md` matches the implemented architecture and
   contains final status/deviation notes.
2. A fresh virtual environment installs the documented prerequisites using the
   documented commands.
3. Importing `vatem` or `app` does not create, alter, or seed a database.
4. A configured app factory can create isolated test applications and database
   paths without module-global mutation.
5. Database migrations create the complete schema from an empty database and
   provide a documented path for compatible existing databases.
6. Demo data creation is explicit, separate from migrations, and does not run
   on application import.
7. No route module contains raw SQL or owns transaction commits.
8. The domain layer imports neither Flask nor SQLite.
9. Enrollment rules have isolated unit coverage for success and all important
   negative cases: duplicate course, full section, schedule clash, missing
   section, and boundary-time schedules.
10. Repository/service integration tests exercise actual SQLite constraints and
    transaction behavior.
11. System tests cover authentication, student enrollment, profile, and admin
    authorization/management workflows.
12. Mutating browser workflows have CSRF protection or a documented,
    justified alternative appropriate to the final deployment model.
13. `README.md`, `docs/ARCHITECTURE.md`, `docs/DEVELOPMENT.md`, and
    `docs/DATA_MODEL.md` accurately describe the final repository.
14. Linting, tests, and coverage commands are documented with actual results;
    no passing result or coverage number is claimed without execution.
15. No hardcoded production secret, unsafe debug default, temporary debugging
    artifact, or stale setup instruction remains.

## Builder Review and Remaining Builder Decisions

A fresh builder review was completed after this design was written. Its five
material questions were answered by the confirmed decisions above. The review
left no unresolved product-level questions. The builder may settle module
naming, whether a very small service should be combined with a neighboring
service, and the exact migration runner mechanics provided the dependency and
boundary rules above remain intact. Any decision that changes the chosen
architecture, data preservation guarantees, or security posture must be
recorded here before implementation continues.

## Implementation Completion Report — 2026-11-19

The approved plan is implemented in the supplied workspace. Python, Flask, and
SQLite remain the platform; the application now uses an app factory, immutable
configuration, explicit SQL migrations, a pure domain layer, application
services, SQLite repositories, Flask blueprints, CSRF protection, layered
pytest coverage, a responsive server-rendered frontend aligned with the
backend data contracts, and separate student, instructor, and administrator
workflows. The package-owned templates and static assets are the only web
assets served by the application.

### Reproducible setup delivered

- Created `.venv` and installed the pinned prerequisites from `requirements.txt`:
  Flask 3.1.3, Flask-WTF 1.3.0, pytest 8.4.2, pytest-cov 6.3.0, and Ruff
  0.17.5.
- Added `pyproject.toml` for test discovery, branch coverage, and Ruff rules.
- Added README, architecture, development, data-model, and administrator setup
  documentation. Administrator and instructor creation are migration-gated CLI
  commands; `create_admin.py` remains a compatibility wrapper.

### Verification evidence

All commands below were executed after the implementation was complete:

| Command | Result |
| --- | --- |
| `.venv/bin/python -m pytest tests/unit` | 20 passed |
| `.venv/bin/python -m pytest tests/integration` | 23 passed |
| `.venv/bin/python -m pytest tests/system` | 16 passed |
| `.venv/bin/python -m pytest` | 77 passed |
| `.venv/bin/python -m pytest --cov=vatem --cov-report=term-missing` | 77 passed; 91% total coverage |
| `.venv/bin/ruff check .` | All checks passed |
| `.venv/bin/python -m flask --app app routes` | Completed; auth, student, instructor, admin, static, and CLI-backed application routes listed |

Coverage gaps are concentrated in defensive migration/configuration errors,
some repository/admin branches, and less-used browser response paths. The
reported 91% is a measurement from the command above, not a minimum threshold.

### Architecture audit and deviations

- Static inspection found no Flask or SQLite imports in `vatem/domain`, no raw
  SQL or transaction commits in `vatem/web`, and no import-time migration or
  seed operation.
- A failed migration now rolls back the complete upgrade and can be retried;
  known legacy databases are checked for required email/enrollment uniqueness,
  and migration 003 rejects section/course mismatches with SQLite triggers.
- Non-development/testing environments reject the default secret, debug mode,
  and disabled CSRF. Browser logout is a CSRF-protected POST operation.
- Schedule tokens are trimmed at the repository boundary, admin edits own and
  commit their transactions, and duplicate-email conflicts are translated to
  a user-facing validation response.
- The frontend was refreshed in place with a responsive shell, accessible
  forms, explicit course-selection controls, backend-derived enrollment and
  capacity states, complete student/admin tables, and browser-contract tests.
- The redundant course shortlist/detail actions were consolidated into a single
  section-selection link per catalog card. Enrolled sections now render in an
  interactive weekly calendar whose blocks link to the matching course detail
  and section.
- Student, instructor, and administrator workflows are now server-side role
  separated. Instructors are assigned to sections through the admin workflow,
  see only their teaching schedule and rosters, and cannot use student
  enrollment routes.
- Uninitialized SQLite schemas now return an actionable 503 setup page for
  database-backed requests, with regression coverage for both login and account
  creation; the migration command remains explicit and is never run during a
  web request.
- The old root `templates/`, `static/`, and `test_flows.py` artifacts were
  removed after the package assets and organized pytest suites were verified.
  This also removed the obsolete template demo credential.
- The workspace is not a Git repository. No isolated worktree or commit could
  be created; work was performed in place because native execution was
  explicitly selected. The final working tree must be copied or committed by
  the owner when version control is introduced.
- Service constructors accept an explicit SQLite connection where a use case
  owns writes, including authentication/profile/admin setup. This keeps commit
  ownership visible while allowing pure fake-based service tests.
- Legacy migration support is intentionally limited to the known schema shape.
  A backup remains mandatory, and unsupported historical shapes fail with a
  diagnostic instead of being reset.

### Operational limitations

The application is intended for local or internal single-process use. SQLite
write concurrency is protected for enrollment by `BEGIN IMMEDIATE` and schema
constraints but is not a high-write distributed deployment strategy. Audit
history, waitlists, public APIs, billing, grading, registrar integrations, and
internet-scale abuse controls remain out of scope.

