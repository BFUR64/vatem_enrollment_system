# VATEM Update Notes

This update applies the Admin and Instructor improvements discussed during the project review.

## Changes

1. **Restored `AdminService` methods.** The `update_student` function had been defined outside the `AdminService` class, which caused the other methods to become nested inside that function. The service methods are now class methods again.
2. **Student record validation.** Admin edits validate academic program, year level, email format, and Philippine-style international phone format. Validation is applied only to fields submitted for update, so partial service updates remain supported.
3. **Instructor account management.** Admins can create, edit, and delete instructor accounts from the Instructors page. Creation does not silently convert an existing student or admin account. Deletion is blocked while the instructor is assigned to any section.
4. **Instructor schedule conflict checks.** Assigning an instructor, creating a section with an instructor, or editing a section now checks for overlapping meeting days and times against that instructor's other assigned sections.
5. **Admin form feedback and preservation.** Invalid student, course, section, and instructor form submissions show a flash notification while retaining the values entered by the admin. Sensitive password fields are not repopulated.
6. **Instructor roster privacy.** Instructor rosters now retrieve and display only the student's name, student ID, and academic program. Email addresses and phone numbers are not selected for the instructor roster response.
7. **Tests.** Added workflow coverage for instructor account management, schedule conflicts, invalid student academic details, roster privacy, and preserving form values after validation errors. Corrected the student-workflow test's missing `get_db` import and made the isolated app import test include the active interpreter's dependency directories.

## Test command

From the project root, with the project's virtual environment activated:

```powershell
py -m pytest -q
```

The full test suite passed in the build environment: **90 passed**.

## Database note

No database schema migration was added. The existing SQLite schema is retained. The included `vatem.db` file was not modified by these source-code changes.
