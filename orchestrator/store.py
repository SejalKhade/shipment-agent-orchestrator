"""Durable state: every finished step is written to SQLite before the next one starts,
so a restarted process resumes where it stopped and never repeats a finished step."""
import json, sqlite3, time

class Store:
    def __init__(self, path=":memory:"):
        self.db = sqlite3.connect(path)
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS steps(shipment_id TEXT, step TEXT, result TEXT,
            attempts INTEGER, PRIMARY KEY(shipment_id, step));
        CREATE TABLE IF NOT EXISTS shipments(shipment_id TEXT PRIMARY KEY, state TEXT, reason TEXT);
        CREATE TABLE IF NOT EXISTS events(shipment_id TEXT, ts REAL, step TEXT, kind TEXT, detail TEXT);
        """)

    def done_steps(self, sid):
        rows = self.db.execute("SELECT step, result FROM steps WHERE shipment_id=?", (sid,))
        return {s: json.loads(r) for s, r in rows}

    def mark_done(self, sid, step, result, attempts):
        self.db.execute("INSERT OR REPLACE INTO steps VALUES(?,?,?,?)", (sid, step, json.dumps(result), attempts))
        self.db.commit()

    def set_state(self, sid, state, reason=""):
        self.db.execute("INSERT OR REPLACE INTO shipments VALUES(?,?,?)", (sid, state, reason))
        self.db.commit()

    def state(self, sid):
        r = self.db.execute("SELECT state, reason FROM shipments WHERE shipment_id=?", (sid,)).fetchone()
        return r or ("NEW", "")

    def log(self, sid, step, kind, detail=""):
        self.db.execute("INSERT INTO events VALUES(?,?,?,?,?)", (sid, time.time(), step, kind, detail))
        self.db.commit()   # events survive a crash too

    def trace(self, sid):
        """What happened to one shipment, in order: the 'see what each agent did and why' view."""
        return self.db.execute("SELECT step, kind, detail FROM events WHERE shipment_id=? ORDER BY rowid", (sid,)).fetchall()

    def escalations(self):
        return self.db.execute("SELECT shipment_id, reason FROM shipments WHERE state='NEEDS_HUMAN'").fetchall()
