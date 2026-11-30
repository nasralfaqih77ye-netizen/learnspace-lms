-- LearnSpace LMS: course catalog, instructor assignments and enrollments
-- Existing courses are preserved. Legacy courses with NULL school_id remain unassigned.

ALTER TABLE courses
    ADD COLUMN IF NOT EXISTS description TEXT NOT NULL DEFAULT '',
    ADD COLUMN IF NOT EXISTS status VARCHAR(20) NOT NULL DEFAULT 'draft',
    ADD COLUMN IF NOT EXISTS created_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
    ADD COLUMN IF NOT EXISTS created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    ADD COLUMN IF NOT EXISTS updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP;

ALTER TABLE courses
    ADD CONSTRAINT courses_status_check
    CHECK (status IN ('draft', 'published', 'archived'));

CREATE INDEX IF NOT EXISTS idx_courses_school_status
    ON courses (school_id, status, id DESC);

CREATE UNIQUE INDEX IF NOT EXISTS uq_courses_id_school
    ON courses (id, school_id);

CREATE UNIQUE INDEX IF NOT EXISTS uq_users_id_school
    ON users (id, school_id);

CREATE TABLE IF NOT EXISTS course_instructors (
    id BIGSERIAL PRIMARY KEY,
    school_id INTEGER NOT NULL REFERENCES schools(id) ON DELETE CASCADE,
    course_id INTEGER NOT NULL,
    instructor_id INTEGER NOT NULL,
    assigned_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
    assigned_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_course_instructor UNIQUE (course_id, instructor_id),
    CONSTRAINT fk_course_instructors_course_school
        FOREIGN KEY (course_id, school_id)
        REFERENCES courses(id, school_id) ON DELETE CASCADE,
    CONSTRAINT fk_course_instructors_user_school
        FOREIGN KEY (instructor_id, school_id)
        REFERENCES users(id, school_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_course_instructors_school_instructor
    ON course_instructors (school_id, instructor_id);

CREATE TABLE IF NOT EXISTS enrollments (
    id BIGSERIAL PRIMARY KEY,
    school_id INTEGER NOT NULL REFERENCES schools(id) ON DELETE CASCADE,
    course_id INTEGER NOT NULL,
    student_id INTEGER NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'enrolled'
        CHECK (status IN ('enrolled', 'completed', 'withdrawn')),
    enrolled_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
    enrolled_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_course_student UNIQUE (course_id, student_id),
    CONSTRAINT fk_enrollments_course_school
        FOREIGN KEY (course_id, school_id)
        REFERENCES courses(id, school_id) ON DELETE CASCADE,
    CONSTRAINT fk_enrollments_student_school
        FOREIGN KEY (student_id, school_id)
        REFERENCES users(id, school_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_enrollments_school_student
    ON enrollments (school_id, student_id, status);

CREATE INDEX IF NOT EXISTS idx_enrollments_school_course
    ON enrollments (school_id, course_id, status);
