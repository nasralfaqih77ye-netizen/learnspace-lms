-- LearnSpace Phases 5-10: assignments, quizzes, grades, certificates, notifications and audit
CREATE TABLE IF NOT EXISTS assignments (
 id BIGSERIAL PRIMARY KEY, school_id INTEGER NOT NULL, course_id INTEGER NOT NULL,
 created_by INTEGER NOT NULL, title VARCHAR(200) NOT NULL, instructions TEXT NOT NULL DEFAULT '',
 due_at TIMESTAMPTZ, max_score NUMERIC(8,2) NOT NULL DEFAULT 100 CHECK(max_score>0),
 status VARCHAR(20) NOT NULL DEFAULT 'published' CHECK(status IN ('draft','published','closed')),
 created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(), updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
 UNIQUE(id,school_id,course_id),
 FOREIGN KEY(course_id,school_id) REFERENCES courses(id,school_id) ON DELETE CASCADE,
 FOREIGN KEY(created_by,school_id) REFERENCES users(id,school_id)
);
CREATE INDEX IF NOT EXISTS idx_assignments_course ON assignments(school_id,course_id,status,due_at);
CREATE TABLE IF NOT EXISTS assignment_submissions (
 id BIGSERIAL PRIMARY KEY, school_id INTEGER NOT NULL, course_id INTEGER NOT NULL,
 assignment_id BIGINT NOT NULL, student_id INTEGER NOT NULL,
 submission_text TEXT NOT NULL DEFAULT '', file_url TEXT NOT NULL DEFAULT '',
 submitted_at TIMESTAMPTZ NOT NULL DEFAULT NOW(), score NUMERIC(8,2),
 feedback TEXT NOT NULL DEFAULT '', graded_by INTEGER, graded_at TIMESTAMPTZ,
 status VARCHAR(20) NOT NULL DEFAULT 'submitted' CHECK(status IN ('submitted','late','graded','returned')),
 UNIQUE(assignment_id,student_id),
 FOREIGN KEY(assignment_id,school_id,course_id) REFERENCES assignments(id,school_id,course_id) ON DELETE CASCADE,
 FOREIGN KEY(student_id,school_id) REFERENCES users(id,school_id),
 FOREIGN KEY(graded_by,school_id) REFERENCES users(id,school_id),
 CHECK(file_url='' OR file_url ~* '^https?://')
);
CREATE TABLE IF NOT EXISTS quizzes (
 id BIGSERIAL PRIMARY KEY, school_id INTEGER NOT NULL, course_id INTEGER NOT NULL,
 created_by INTEGER NOT NULL, title VARCHAR(200) NOT NULL, description TEXT NOT NULL DEFAULT '',
 questions JSONB NOT NULL DEFAULT '[]'::jsonb,
 time_limit_minutes INTEGER NOT NULL DEFAULT 30 CHECK(time_limit_minutes BETWEEN 1 AND 600),
 max_attempts INTEGER NOT NULL DEFAULT 1 CHECK(max_attempts BETWEEN 1 AND 20),
 pass_score NUMERIC(5,2) NOT NULL DEFAULT 50 CHECK(pass_score BETWEEN 0 AND 100),
 status VARCHAR(20) NOT NULL DEFAULT 'draft' CHECK(status IN ('draft','published','closed')),
 available_from TIMESTAMPTZ, available_until TIMESTAMPTZ,
 created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(), updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
 UNIQUE(id,school_id,course_id),
 FOREIGN KEY(course_id,school_id) REFERENCES courses(id,school_id) ON DELETE CASCADE,
 FOREIGN KEY(created_by,school_id) REFERENCES users(id,school_id)
);
CREATE TABLE IF NOT EXISTS quiz_attempts (
 id BIGSERIAL PRIMARY KEY, school_id INTEGER NOT NULL, course_id INTEGER NOT NULL,
 quiz_id BIGINT NOT NULL, student_id INTEGER NOT NULL,
 answers JSONB NOT NULL DEFAULT '{}'::jsonb, score NUMERIC(8,2),
 started_at TIMESTAMPTZ NOT NULL DEFAULT NOW(), submitted_at TIMESTAMPTZ,
 status VARCHAR(20) NOT NULL DEFAULT 'in_progress' CHECK(status IN ('in_progress','submitted','graded','expired')),
 UNIQUE(id,school_id,course_id),
 FOREIGN KEY(quiz_id,school_id,course_id) REFERENCES quizzes(id,school_id,course_id) ON DELETE CASCADE,
 FOREIGN KEY(student_id,school_id) REFERENCES users(id,school_id)
);
CREATE TABLE IF NOT EXISTS grades (
 id BIGSERIAL PRIMARY KEY, school_id INTEGER NOT NULL, course_id INTEGER NOT NULL,
 student_id INTEGER NOT NULL, source_type VARCHAR(20) NOT NULL CHECK(source_type IN ('assignment','quiz','manual')),
 source_id BIGINT, title VARCHAR(200) NOT NULL, score NUMERIC(8,2) NOT NULL CHECK(score>=0),
 max_score NUMERIC(8,2) NOT NULL CHECK(max_score>0 AND score<=max_score),
 feedback TEXT NOT NULL DEFAULT '', graded_by INTEGER, graded_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
 FOREIGN KEY(course_id,school_id) REFERENCES courses(id,school_id) ON DELETE CASCADE,
 FOREIGN KEY(student_id,school_id) REFERENCES users(id,school_id),
 FOREIGN KEY(graded_by,school_id) REFERENCES users(id,school_id)
);
CREATE INDEX IF NOT EXISTS idx_grades_student ON grades(school_id,course_id,student_id);
CREATE TABLE IF NOT EXISTS certificates (
 id BIGSERIAL PRIMARY KEY, school_id INTEGER NOT NULL, course_id INTEGER NOT NULL,
 student_id INTEGER NOT NULL, certificate_code VARCHAR(80) NOT NULL UNIQUE,
 issued_at TIMESTAMPTZ NOT NULL DEFAULT NOW(), revoked_at TIMESTAMPTZ,
 UNIQUE(course_id,student_id),
 FOREIGN KEY(course_id,school_id) REFERENCES courses(id,school_id) ON DELETE CASCADE,
 FOREIGN KEY(student_id,school_id) REFERENCES users(id,school_id)
);
CREATE TABLE IF NOT EXISTS notifications (
 id BIGSERIAL PRIMARY KEY, school_id INTEGER NOT NULL, user_id INTEGER NOT NULL,
 title VARCHAR(200) NOT NULL, message TEXT NOT NULL, link TEXT NOT NULL DEFAULT '',
 created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(), read_at TIMESTAMPTZ,
 FOREIGN KEY(user_id,school_id) REFERENCES users(id,school_id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_notifications_user ON notifications(school_id,user_id,created_at DESC);
CREATE TABLE IF NOT EXISTS audit_logs (
 id BIGSERIAL PRIMARY KEY, school_id INTEGER, actor_id INTEGER, action VARCHAR(120) NOT NULL,
 entity_type VARCHAR(80) NOT NULL, entity_id TEXT, details JSONB NOT NULL DEFAULT '{}'::jsonb,
 ip_address INET, created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
 FOREIGN KEY(actor_id) REFERENCES users(id) ON DELETE SET NULL
);
CREATE INDEX IF NOT EXISTS idx_audit_school_time ON audit_logs(school_id,created_at DESC);
