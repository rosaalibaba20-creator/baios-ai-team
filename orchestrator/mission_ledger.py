"""Durable local mission claims; one SQLite file on a persistent single host."""
import sqlite3
from contextlib import closing

class MissionLedger:
    def __init__(self, path):
        self.path = path
        with closing(sqlite3.connect(path)) as db, db:
            db.execute("CREATE TABLE IF NOT EXISTS missions (id TEXT PRIMARY KEY, owner TEXT NOT NULL, status TEXT NOT NULL CHECK(status IN ('running','passed','failed')))")
    def claim(self, mission, owner):
        if not isinstance(mission, str) or not mission.strip() or not isinstance(owner, str) or not owner.strip():
            raise ValueError("Nonempty mission and owner required")
        with closing(sqlite3.connect(self.path)) as db, db:
            return db.execute("INSERT OR IGNORE INTO missions VALUES (?,?,'running')", (mission, owner)).rowcount == 1
    def finish(self, mission, owner, status):
        if status not in ('passed','failed'):
            raise ValueError("Invalid terminal status")
        with closing(sqlite3.connect(self.path)) as db, db:
            return db.execute("UPDATE missions SET status=? WHERE id=? AND owner=? AND status='running'", (status, mission, owner)).rowcount == 1
    def read(self, mission):
        with closing(sqlite3.connect(self.path)) as db:
            return db.execute("SELECT owner,status FROM missions WHERE id=?", (mission,)).fetchone()

    def recover(self, mission, previous_owner, new_owner, *, confirmed_stopped=False):
        """Transfer an interrupted mission only after external stop verification.

        Owner identifiers must be unique per attempt. Never infer death from age.
        """
        if confirmed_stopped is not True:
            raise ValueError("Previous worker stop must be verified")
        if any(not isinstance(v, str) or not v.strip() for v in (mission, previous_owner, new_owner)) or previous_owner == new_owner:
            raise ValueError("Distinct nonempty attempt owners required")
        with closing(sqlite3.connect(self.path)) as db, db:
            return db.execute("UPDATE missions SET owner=? WHERE id=? AND owner=? AND status='running'", (new_owner, mission, previous_owner)).rowcount == 1
