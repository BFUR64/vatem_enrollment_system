ALTER TABLE courses
  ADD COLUMN eligible_programs TEXT;

CREATE TABLE IF NOT EXISTS completed_courses (
  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  course_code TEXT NOT NULL REFERENCES courses(code) ON DELETE CASCADE,
  completed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  completed_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
  PRIMARY KEY (user_id, course_code)
);

CREATE INDEX IF NOT EXISTS idx_completed_courses_user_id
  ON completed_courses(user_id);
