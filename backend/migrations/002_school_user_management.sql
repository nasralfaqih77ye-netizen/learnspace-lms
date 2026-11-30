-- Online-LMS: school user management and account status
ALTER TABLE users
ADD COLUMN IF NOT EXISTS is_active BOOLEAN NOT NULL DEFAULT TRUE;

CREATE INDEX IF NOT EXISTS idx_users_school_role
ON users (school_id, role);

CREATE INDEX IF NOT EXISTS idx_users_school_active
ON users (school_id, is_active);
