CREATE TABLE IF NOT EXISTS watchdog_attempts (
 repo TEXT NOT NULL,
 workflow TEXT NOT NULL,
 run_id TEXT NOT NULL,
 attempt INTEGER NOT NULL CHECK(attempt >= 1),
 event_type TEXT NOT NULL,
 head_sha TEXT NOT NULL,
 status TEXT NOT NULL,
 started_at INTEGER NOT NULL,
 completed_at INTEGER,
 observed_at INTEGER NOT NULL,
 PRIMARY KEY(repo, run_id, attempt)
);
CREATE INDEX IF NOT EXISTS idx_watchdog_attempts_repo_started
 ON watchdog_attempts(repo, started_at);
