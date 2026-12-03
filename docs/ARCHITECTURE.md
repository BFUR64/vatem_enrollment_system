# Architecture

VATEM is a modular monolith. The deployment boundary is still one Flask
application and one SQLite database, but the code has explicit ownership for
HTTP, use cases, domain rules, persistence, and database lifecycle.

## Dependency direction

```mermaid
flowchart TD
    Entry[app.py / Flask CLI] --> Factory[vatem.create_app]
    Factory --> Web[vatem.web blueprints]
    Factory --> DB[vatem.db lifecycle and CLI]
    Web --> Services[vatem.services]
    Web --> Repos[vatem.repositories]
    Services --> Domain[vatem.domain]
    Services --> Repos
    Services --> Tx[db.transactions]
    Repos --> DomainEntities[domain.entities]
    Repos --> SQLite[(SQLite)]
    DB --> SQLite
```

The intended rules are:

- `vatem.domain` contains standard-library entities and pure policy. It does
  not import Flask or SQLite.
- `vatem.services` owns application use cases and transaction boundaries. It
  depends on repository-shaped interfaces where a fake is useful in unit
  tests.
- `vatem.repositories` owns SQL and maps rows to domain entities. It receives
  an explicit `sqlite3.Connection`.
- `vatem.web` translates requests, sessions, service results, and errors into
  responses. Route modules contain no raw SQL and do not commit transactions.
- `vatem.db` owns connection configuration, migrations, explicit seed data,
  and the Flask CLI commands.

## Application startup

`vatem.create_app()` resolves an immutable `Settings` value, constructs the
Flask application, registers CSRF protection, request database teardown, CLI
commands, blueprints, and error handlers. It does not open SQLite, run
migrations, or seed data. The compatibility `app.py` module only exposes
`app = create_app()` and runs the development server under its main guard.

The first request opens a connection through `vatem.web.database.get_db()`.
The request teardown closes it. Schema changes happen only through
`db-upgrade` or the explicit commands that call it.

## Request flow

```mermaid
sequenceDiagram
    participant Browser
    participant Route as web blueprint
    participant Service as application service
    participant Repo as repository
    participant DB as SQLite

    Browser->>Route: HTTP request
    Route->>Service: typed use-case input
    Service->>Repo: read/write through explicit connection
    Repo->>DB: SQL
    DB-->>Repo: rows
    Repo-->>Service: entities/result
    Service-->>Route: result or domain/service error
    Route-->>Browser: redirect, template, or HTTP error
```

Authentication loads a user into `flask.g` before each request. The
`student_required`, `instructor_required`, and `admin_required` helpers enforce
session and role checks for the three separate workflows. Mutating forms are
protected by Flask-WTF CSRF when `WTF_CSRF_ENABLED` is true. CSRF, 403, and 404
failures are converted to small error responses by `vatem.web.errors`.

## Enrollment transaction

```mermaid
flowchart TD
    Start[POST section enrollment] --> Begin[BEGIN IMMEDIATE]
    Begin --> Candidate[Load candidate section and live count]
    Candidate --> Existing[Load student's enrolled sections]
    Existing --> Policy[evaluate_enrollment]
    Policy -->|missing| Reject[Return stable failure code]
    Policy -->|duplicate/full/conflict| Reject
    Policy -->|allowed| Insert[Insert enrollment]
    Insert --> Commit[Commit]
    Commit --> Success[Return enrolled result]
```

`Section.taken` is `base_taken + live_taken`; available slots are clamped at
zero. `sections_overlap` requires a shared day and strictly overlapping time
intervals, so adjacent sections do not conflict. A student can enroll only
once per course, even if a second section has a different schedule. The
service evaluates policy and inserts within one `BEGIN IMMEDIATE` transaction,
while SQLite unique/foreign-key constraints remain a persistence-level guard.

## Error handling

- Pure policy returns `EnrollmentDecision` codes: `allowed`, `missing`,
  `duplicate_course`, `full`, and `schedule_conflict`.
- Services expose typed result objects or raise service errors such as
  validation, conflict, authorization, and not-found errors.
- Web adapters decide whether to flash and redirect, render a validation page,
  or return an HTTP error. They do not reinterpret database rows as policy.
- SQLite constraint failures are allowed to surface to the request boundary
  where the web adapter can provide the appropriate user-facing response; the
  integration suite verifies the important constraints and rollback paths.

## Module responsibilities

| Area | Responsibility |
| --- | --- |
| `vatem/config.py` | Parse environment and reject unsafe production defaults |
| `vatem/domain/` | Immutable records, normalization, schedule and enrollment policy |
| `vatem/services/` | Authentication, catalog, enrollment, profile, instructor, and admin use cases |
| `vatem/repositories/` | User, catalog, enrollment, instructor, and admin SQL adapters |
| `vatem/db/` | Connections, migration ledger, seed data, transaction helper, CLI |
| `vatem/web/` | Student, instructor, and admin blueprints, role guards, request DB, responsive templates/static assets, CSRF/error adapters |
| `tests/` | Unit, integration, and system verification at the corresponding boundary |

## Deliberate trade-offs

No ORM or dependency-injection framework was introduced. Explicit connection
and repository construction keeps the small application inspectable and makes
service tests straightforward. SQLite remains appropriate for local/internal
use, but write concurrency is intentionally bounded; a move to a larger
deployment would require a database and locking review rather than only a
configuration change.
