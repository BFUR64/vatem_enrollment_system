# SDD ledger — plan: docs/superpowers/plans/2026-11-19-vatem-architecture-modernization.md

Execution mode: native, in supplied workspace.

Ruling: This workspace is not a Git repository, so no isolated Git worktree or commits are possible; continue in place because the user explicitly selected native execution and the plan contains no destructive operations. Cost if wrong: changes are not branch-isolated and must be reviewed or copied into version control manually later.

Ruling: The packaged SDD scripts require Git metadata and `task-done` is not present in the installed scripts directory; use the plan's task briefs directly and record task completion manually after running each named verification command. Cost if wrong: progress bookkeeping is less automated, so every task completion must include the exact command and observed result here.

Pre-flight: Task 1 produces `create_app` and `Settings`, consumed by Task 2 for configuration and database lifecycle; interfaces agree on `DATABASE_PATH` and `migrations_path`.
Pre-flight: Task 2 produces `open_connection`, `upgrade_database`, Flask `get_db`, and the schema, consumed by Tasks 4 and 6; interfaces agree on explicit `sqlite3.Connection` ownership and no import-time migration.
Pre-flight: Task 3 produces `Section`, `EnrollmentDecision`, and validation types, consumed by Task 5; interfaces agree on pure domain functions and stable decision codes.
Pre-flight: Task 4 produces repository protocols and `transaction`, consumed by Task 5; interfaces agree on explicit connection injection and service-owned transaction boundaries.
Pre-flight: Task 5 produces service methods and `EnrollmentResult`, consumed by Task 6; interfaces agree that web code translates result codes and owns HTTP/session behavior.
Pre-flight: Task 6 produces blueprints, CLI registration hooks, and security helpers, consumed by Task 7 and Task 8; interfaces agree on app-factory registration and test-client workflows.

Task 1: complete (no Git commit; tests: `.venv/bin/python -m pytest tests/unit/test_app_factory.py -v` → 2 passed; `.venv/bin/ruff check app.py vatem tests` → All checks passed; `.venv/bin/python -m pytest -q` → 2 passed). The legacy `test_flows.py` is not collected by the default suite because it has no pytest test functions and fails only when explicitly collected against the intentionally removed `app.init_db()` API; replacement coverage is planned for Tasks 5–6.

Task 2: complete (no Git commit; tests: `.venv/bin/python -m pytest tests/integration/test_migrations.py tests/integration/test_seed.py -v` → 3 passed; `.venv/bin/ruff check vatem tests` → All checks passed; `.venv/bin/python -m pytest -q` → 5 passed; CLI `db-upgrade` and `seed-demo --password` both completed successfully against an isolated temporary database).

Task 3: complete (no Git commit; tests: `.venv/bin/python -m pytest tests/unit -v` → 11 passed; domain import-boundary assertion → passed; `.venv/bin/ruff check vatem/domain tests/unit` → All checks passed).

Task 4: complete (no Git commit; tests: `.venv/bin/python -m pytest tests/integration/test_repositories.py -v` → 6 passed; `.venv/bin/ruff check vatem/repositories vatem/db tests/integration` → All checks passed; `.venv/bin/python -m pytest -q` → 20 passed).

Task 5: complete (no Git commit; tests: `.venv/bin/python -m pytest tests/unit/test_services_with_fakes.py tests/integration/test_services.py -v` → 11 passed; `.venv/bin/ruff check vatem/services vatem/repositories tests/unit/test_services_with_fakes.py tests/integration/test_services.py` → All checks passed; `.venv/bin/python -m pytest -q` → 31 passed).

Task 6: complete (no Git commit; tests: `.venv/bin/python -m pytest tests/system -v` → 10 passed; `.venv/bin/ruff check vatem tests` → All checks passed; `.venv/bin/python -m flask --app app routes` → auth/student/admin blueprints listed; `.venv/bin/python -m pytest -q` → 41 passed). The new package templates/static assets became authoritative; Task 8 removed the unreferenced original root assets.

Task 7: complete (no Git commit; tests: `.venv/bin/python -m pytest tests/system/test_cli.py -v` → 4 passed; `.venv/bin/ruff check vatem tests` → All checks passed; `.venv/bin/python -m pytest -q` → 45 passed). Added the migration-gated `create-admin` Flask command, transactional create/promote service path, compatibility wrapper, and reproducible admin setup instructions. The CLI rejects passwords shorter than 12 characters before prompting for names and preserves enrollments when promoting an existing student.

Task 8: complete (no Git commit; documentation checks → 2 passed; unit suite → 20 passed; integration suite → 23 passed; system suite → 16 passed; full `.venv/bin/python -m pytest` → 59 passed; `.venv/bin/python -m pytest --cov=vatem --cov-report=term-missing` → 59 passed, 90% total coverage; `.venv/bin/ruff check .` → All checks passed; `.venv/bin/python -m flask --app app routes` → completed with auth/student/admin/static routes). Added README, architecture, development, data-model, and documentation accuracy checks; retired stale root templates/static assets and `test_flows.py`; converted logout to CSRF-protected POST; added migration rollback/retry, secure non-local configuration, legacy uniqueness, schedule normalization, section/course consistency, last-seat, CSRF, and duplicate-email regression coverage. Independent final review findings were verified and addressed.

Frontend modernization update 2026-11-26: added responsive/accessibility-focused Jinja templates and self-contained CSS across auth, student, and admin workflows; added four frontend contract tests; verified live browser flows for login, dashboard, course selection/review, enrollment, and admin dashboard. Final verification: 68 tests passed, 92% coverage, Ruff clean, and no external font/static fetch dependency.

Follow-up frontend cleanup: added the self-contained `brand.svg` favicon after live browser verification exposed a `/favicon.ico` 404; the frontend contract suite now checks the favicon link and the final full suite remains green.

Auth setup follow-up 2026-11-26: an empty default SQLite file caused raw `no such table: users` errors when the server was started before migration. Added regression coverage for login and signup, an actionable 503 setup page, README guidance, and initialized the empty local `vatem.db` with the three migrations. Final verification: 65 tests passed, 91% coverage, Ruff clean.

Catalog/calendar follow-up 2026-11-26: removed the session-backed course shortlist and duplicate catalog detail action; each catalog card now has one section-selection link. Added a backend-generated weekly schedule view model and interactive calendar page, with each enrolled block linking to the exact course section. Browser-verified the catalog, calendar, and block-to-course navigation; preserved course dropping on enrolled course details. Final verification: 68 tests passed, 92% coverage, Ruff clean.

Role separation follow-up 2026-11-26: added migration 004 with nullable `sections.instructor_id`, server-side student/instructor/admin guards, a separate instructor dashboard and assigned-section roster workflow, admin instructor management and section assignment, `create-instructor` CLI setup, and seeded instructor demo data. Final verification: 77 tests passed, 91% coverage, Ruff clean; route listing includes all three workspaces.

