-- LearnSpace Phase 4: Learning Content & Lessons
CREATE TABLE IF NOT EXISTS course_sections (
    id BIGSERIAL PRIMARY KEY,
    school_id INTEGER NOT NULL,
    course_id INTEGER NOT NULL,
    title VARCHAR(180) NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    sort_order INTEGER NOT NULL DEFAULT 0 CHECK (sort_order >= 0),
    is_published BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_course_sections_scope UNIQUE (id, school_id, course_id),
    CONSTRAINT fk_course_sections_course FOREIGN KEY (course_id, school_id)
      REFERENCES courses (id, school_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_course_sections_order
ON course_sections (school_id, course_id, sort_order, id);

CREATE TABLE IF NOT EXISTS lessons (
    id BIGSERIAL PRIMARY KEY,
    school_id INTEGER NOT NULL,
    course_id INTEGER NOT NULL,
    section_id BIGINT NOT NULL,
    title VARCHAR(200) NOT NULL,
    lesson_type VARCHAR(20) NOT NULL DEFAULT 'text'
      CHECK (lesson_type IN ('text','video','resource','mixed')),
    content TEXT NOT NULL DEFAULT '',
    video_url TEXT NOT NULL DEFAULT '',
    resource_url TEXT NOT NULL DEFAULT '',
    duration_minutes INTEGER NOT NULL DEFAULT 0 CHECK (duration_minutes BETWEEN 0 AND 1440),
    sort_order INTEGER NOT NULL DEFAULT 0 CHECK (sort_order >= 0),
    status VARCHAR(20) NOT NULL DEFAULT 'draft'
      CHECK (status IN ('draft','published')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_lessons_scope UNIQUE (id, school_id, course_id),
    CONSTRAINT fk_lessons_section FOREIGN KEY (section_id, school_id, course_id)
      REFERENCES course_sections (id, school_id, course_id) ON DELETE CASCADE,
    CONSTRAINT chk_lesson_video_url CHECK (video_url = '' OR video_url ~* '^https?://'),
    CONSTRAINT chk_lesson_resource_url CHECK (resource_url = '' OR resource_url ~* '^https?://')
);

CREATE INDEX IF NOT EXISTS idx_lessons_section_order
ON lessons (school_id, course_id, section_id, sort_order, id);

CREATE TABLE IF NOT EXISTS lesson_progress (
    id BIGSERIAL PRIMARY KEY,
    school_id INTEGER NOT NULL,
    course_id INTEGER NOT NULL,
    lesson_id BIGINT NOT NULL,
    student_id INTEGER NOT NULL,
    completed_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_lesson_progress UNIQUE (lesson_id, student_id),
    CONSTRAINT fk_lesson_progress_lesson FOREIGN KEY (lesson_id, school_id, course_id)
      REFERENCES lessons (id, school_id, course_id) ON DELETE CASCADE,
    CONSTRAINT fk_lesson_progress_student FOREIGN KEY (student_id, school_id)
      REFERENCES users (id, school_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_lesson_progress_student_course
ON lesson_progress (school_id, course_id, student_id);
