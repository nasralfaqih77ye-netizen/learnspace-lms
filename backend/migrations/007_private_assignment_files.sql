-- Private attachment storage key, distinct from external HTTP(S) file_url values.
ALTER TABLE assignment_submissions
  ADD COLUMN IF NOT EXISTS file_key TEXT NOT NULL DEFAULT '';
CREATE INDEX IF NOT EXISTS idx_assignment_submissions_file_key
  ON assignment_submissions(assignment_id, file_key)
  WHERE file_key <> '';
