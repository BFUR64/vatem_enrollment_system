ALTER TABLE sections
  ADD COLUMN instructor_id INTEGER REFERENCES users(id) ON DELETE SET NULL;

CREATE INDEX IF NOT EXISTS idx_sections_instructor_id
  ON sections(instructor_id);
