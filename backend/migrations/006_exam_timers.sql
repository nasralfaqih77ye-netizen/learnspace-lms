-- LearnSpace migration 006: server-enforced quiz attempts
ALTER TABLE quiz_attempts
  ADD COLUMN IF NOT EXISTS expires_at TIMESTAMPTZ,
  ADD COLUMN IF NOT EXISTS max_score NUMERIC(8,2);
CREATE INDEX IF NOT EXISTS idx_quiz_attempts_student_status
  ON quiz_attempts(school_id, quiz_id, student_id, status);
