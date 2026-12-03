CREATE TABLE IF NOT EXISTS users (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  role TEXT NOT NULL DEFAULT 'student',
  first_name TEXT NOT NULL,
  last_name TEXT NOT NULL,
  phone TEXT,
  email TEXT NOT NULL UNIQUE,
  password_hash TEXT NOT NULL,
  student_id TEXT,
  program TEXT,
  year_level INTEGER,
  address TEXT,
  elementary TEXT,
  secondary TEXT,
  last_school TEXT,
  hs_strand TEXT,
  lrn TEXT,
  civil_status TEXT,
  gender TEXT,
  dob TEXT,
  pob TEXT,
  nationality TEXT,
  religion TEXT
);

CREATE TABLE IF NOT EXISTS courses (
  code TEXT PRIMARY KEY,
  title TEXT NOT NULL,
  units INTEGER NOT NULL,
  description TEXT,
  department TEXT,
  year_level INTEGER,
  prerequisite TEXT,
  availability_pending INTEGER NOT NULL DEFAULT 0,
  sort_order INTEGER
);

CREATE TABLE IF NOT EXISTS sections (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  course_code TEXT NOT NULL REFERENCES courses(code),
  label TEXT NOT NULL,
  days TEXT NOT NULL,
  start TEXT NOT NULL,
  end TEXT NOT NULL,
  room TEXT,
  instructor TEXT,
  capacity INTEGER NOT NULL,
  base_taken INTEGER NOT NULL,
  UNIQUE (course_code, label)
);

CREATE TABLE IF NOT EXISTS enrollments (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  section_id INTEGER NOT NULL REFERENCES sections(id),
  course_code TEXT NOT NULL REFERENCES courses(code),
  UNIQUE (user_id, course_code)
);
