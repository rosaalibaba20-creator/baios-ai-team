import pathlib
import re
import sqlite3
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]

class WatchdogAttemptHistoryTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        migration = (ROOT / "cloudflare/migrations/0001_watchdog_attempts.sql").read_text()
        self.db.executescript(migration)
        self.db.executescript(migration)
        source = (ROOT / "cloudflare/watchdog-5.2-rc2.mjs").read_text()
        self.sql = re.search(r"INSERT INTO watchdog_attempts .*?(?=\x60)", source, re.S).group()

    def tearDown(self):
        self.db.close()

    def save(self, attempt, status, completed=None, sha="a"*40):
        self.db.execute(self.sql, ("team", "engine.yml", "123", attempt, "schedule",
                                  sha, status, 100, completed, 200))

    def rows(self):
        return self.db.execute("SELECT attempt,status,completed_at FROM watchdog_attempts ORDER BY attempt").fetchall()

    def test_attempts_are_independent(self):
        self.save(1,"failure",150)
        self.save(2,"success",180)
        self.assertEqual(self.rows(), [(1,"failure",150),(2,"success",180)])

    def test_final_result_cannot_be_overwritten(self):
        self.save(1,"failure",150)
        self.save(1,"success",180)
        self.assertEqual(self.rows(), [(1,"failure",150)])

    def test_pending_attempt_can_complete(self):
        self.save(1,"in_progress")
        self.save(1,"success",180)
        self.assertEqual(self.rows(), [(1,"success",180)])

    def test_conflicting_sha_cannot_update(self):
        self.save(1,"in_progress")
        self.save(1,"success",180,sha="b"*40)
        self.assertEqual(self.rows(), [(1,"in_progress",None)])

    def test_invalid_attempt_rejected(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.save(0,"success",180)
