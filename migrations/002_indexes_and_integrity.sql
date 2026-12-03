CREATE INDEX IF NOT EXISTS idx_enrollments_user_id ON enrollments(user_id);
CREATE INDEX IF NOT EXISTS idx_enrollments_section_id ON enrollments(section_id);
CREATE INDEX IF NOT EXISTS idx_enrollments_course_code ON enrollments(course_code);
CREATE INDEX IF NOT EXISTS idx_sections_course_code ON sections(course_code);
CREATE INDEX IF NOT EXISTS idx_courses_sort_order ON courses(sort_order, code);
CREATE UNIQUE INDEX IF NOT EXISTS idx_users_email_nocase ON users(email COLLATE NOCASE);
