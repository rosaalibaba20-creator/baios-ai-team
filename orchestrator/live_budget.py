"""Conservative reservations; never refund uncertain provider charges."""
import datetime
import sqlite3

LIMIT = 10000  # US cents, UTC day
TOTAL_LIMIT = 29963  # authorized remaining credit snapshot

def reserve(path, call_id, maximum_cents, *, verified_provider_cap=False):
    if verified_provider_cap is not True:
        raise ValueError("Verified provider-side cost bound required")
    if type(maximum_cents) is not int or not 0 < maximum_cents <= LIMIT:
        raise ValueError("Invalid cost bound")
    day = datetime.datetime.now(datetime.timezone.utc).date().isoformat()
    with sqlite3.connect(path, isolation_level=None) as db:
        db.execute("CREATE TABLE IF NOT EXISTS reservations (id TEXT PRIMARY KEY, day TEXT, cents INTEGER)")
        db.execute("BEGIN IMMEDIATE")
        if db.execute("SELECT 1 FROM reservations WHERE id=?", (call_id,)).fetchone():
            db.rollback()
            return False
        total = db.execute("SELECT COALESCE(SUM(cents),0) FROM reservations WHERE day=?", (day,)).fetchone()[0]
        lifetime = db.execute("SELECT COALESCE(SUM(cents),0) FROM reservations").fetchone()[0]
        if total + maximum_cents > LIMIT or lifetime + maximum_cents > TOTAL_LIMIT:
            db.rollback()
            return False
        db.execute("INSERT INTO reservations VALUES (?,?,?)", (call_id, day, maximum_cents))
        db.commit()
        return True
