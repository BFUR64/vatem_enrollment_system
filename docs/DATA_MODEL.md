# Data Model

The database is SQLite with foreign keys enabled on every application
connection. The schema is created by ordered SQL files under `migrations/` and
tracks applied files in `schema_migrations`.

## Relationships

```mermaid
erDiagram
    USERS ||--o{ ENROLLMENTS : owns
    USERS ||--o{ SECTIONS : teaches
    COURSES ||--o{ SECTIONS : offers
    SECTIONS ||--o{ ENROLLMENTS : receives
    COURSES ||--o{ ENROLLMENTS : identifies

    USERS {
        integer id PK
        text role
        text email UK
        text password_hash
        text student_id
        text profile_fields
    }
    COURSES {
        text code PK
        text title
        integer units
        text catalog_metadata
    }
    SECTIONS {
        integer id PK
        text course_code FK
        text label
        text days
        text start
        text end
        integer capacity
        integer base_taken
        integer instructor_id FK
    }
    ENROLLMENTS {
        integer id PK
        integer user_id FK
        integer section_id FK
        text course_code FK
    }
```

## Tables

### `users`

`id` is the integer primary key. `role` is application-managed as `student`,
`instructor`, or `admin`; the schema default is `student`. `email` is required and unique with
case-insensitive lookup/indexing. `password_hash` stores a Werkzeug hash, never
the submitted password. The remaining columns preserve the current profile and
student fields: names, phone, student ID, program, year level, address,
schooling history, strand, LRN, civil status, gender, date/place of birth,
nationality, and religion.

Students use the public signup flow. Instructor and administrator accounts are
created through migration-gated administrator CLI commands; they do not receive
student enrollment permissions.

### `courses`

`code` is the primary key. The table stores title, units, description,
department, year-level metadata, prerequisite text, an availability-pending
flag, and optional display order.

### `sections`

Each section belongs to a course through `course_code`. `days`, `start`, and
`end` are stored as normalized text values and converted to domain values by
the catalog repository. `capacity` is the maximum section size and
`base_taken` is the baseline count carried from the source catalog. Live
enrollments are counted from `enrollments`; the domain exposes
`base_taken + live_taken` as `Section.taken`.

The pair `(course_code, label)` is unique. A section's available slots are
`max(capacity - taken, 0)`.

`instructor_id` is nullable so existing sections remain valid during migration.
When populated, it references a user whose application role is `instructor`;
the admin service validates that role before assigning a section. The legacy
`instructor` text remains as a display fallback for imported catalog data.

### `enrollments`

Each row associates one user with one section and repeats the course code for
simple queries. Foreign keys point to `users`, `sections`, and `courses`.
`(user_id, course_code)` is unique, enforcing one section per course for each
student even when two sections have different schedules. Deleting a user
cascades to their enrollment rows; the admin service also explicitly deletes
enrollments before deleting a student. Deleting an enrollment is an admin or
student use case, not a direct route-level SQL operation.

## Indexes and constraints

Migration `002_indexes_and_integrity.sql` adds:

- `idx_enrollments_user_id`
- `idx_enrollments_section_id`
- `idx_enrollments_course_code`
- `idx_sections_course_code`
- `idx_courses_sort_order`
- `idx_users_email_nocase` (unique)

Migration `003_enrollment_consistency.sql` adds insert/update triggers that
reject an enrollment whose `course_code` does not match its referenced
section.

Migration `004_role_separation.sql` adds the nullable `sections.instructor_id`
foreign key and its lookup index.

Foreign keys are enabled per connection. The enrollment table has foreign-key
references and a unique user/course constraint. Repository and service tests
exercise those constraints in addition to the domain policy checks.

## Enrollment invariants

The enrollment service evaluates a candidate inside a `BEGIN IMMEDIATE`
transaction after loading the student's current sections. It rejects missing
or malformed sections, duplicate courses, full sections, and strictly
overlapping schedules on shared days. Adjacent time intervals are allowed.
The final insert is still protected by the database constraint.

## Migration and legacy handling

`001_initial_schema.sql` creates the complete current schema without demo rows.
`002_indexes_and_integrity.sql` adds indexes and case-insensitive email
uniqueness, `003_enrollment_consistency.sql` adds the section/course
integrity triggers, and `004_role_separation.sql` adds instructor assignments.
On a fresh database the migration ledger is created and
all files are applied. On the known legacy shape, the runner verifies the
expected tables and required uniqueness, adds missing `users` columns such as
`role`, records the initial migration as a baseline, and applies the remaining
migrations.

The compatibility logic intentionally refuses unsupported missing tables or
non-user missing columns. Always take a backup before upgrading; a different
historical schema requires manual inspection and a deliberate migration.
