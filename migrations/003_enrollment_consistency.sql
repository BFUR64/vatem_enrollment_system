CREATE TRIGGER IF NOT EXISTS trg_enrollments_section_course_insert
BEFORE INSERT ON enrollments
FOR EACH ROW
WHEN NOT EXISTS (
  SELECT 1 FROM sections
  WHERE id = NEW.section_id AND course_code = NEW.course_code
)
BEGIN
  SELECT RAISE(ABORT, 'enrollment section/course mismatch');
END;

CREATE TRIGGER IF NOT EXISTS trg_enrollments_section_course_update
BEFORE UPDATE OF section_id, course_code ON enrollments
FOR EACH ROW
WHEN NOT EXISTS (
  SELECT 1 FROM sections
  WHERE id = NEW.section_id AND course_code = NEW.course_code
)
BEGIN
  SELECT RAISE(ABORT, 'enrollment section/course mismatch');
END;
