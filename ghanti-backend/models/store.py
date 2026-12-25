"""Model: SQLite storage."""
import json, sqlite3
from pathlib import Path
DATA = Path(__file__).resolve().parent.parent / "data"; DATA.mkdir(exist_ok=True)
DB = DATA / "ghanti.db"
def _db():
    c = sqlite3.connect(DB)
    c.execute("CREATE TABLE IF NOT EXISTS kv (k TEXT PRIMARY KEY, v TEXT)")
    c.execute("CREATE TABLE IF NOT EXISTS waitlist (id INTEGER PRIMARY KEY AUTOINCREMENT, email TEXT NOT NULL, joined_at TEXT NOT NULL)")
    sql=c.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='waitlist'").fetchone()[0]
    if "UNIQUE" in sql.upper():  # migrate old table so duplicate signups are kept
        c.executescript("CREATE TABLE waitlist_new (id INTEGER PRIMARY KEY AUTOINCREMENT, email TEXT NOT NULL, joined_at TEXT NOT NULL); INSERT INTO waitlist_new SELECT * FROM waitlist; DROP TABLE waitlist; ALTER TABLE waitlist_new RENAME TO waitlist;")
    return c
def add_waitlist(email, joined_at):
    c=_db(); c.execute("INSERT INTO waitlist(email,joined_at) VALUES (?,?)", (email, joined_at)); c.commit(); c.close(); return True
def tables():
    c=_db(); names=[r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]
    out=[]
    for name in names:
        cols=[r[1] for r in c.execute(f'PRAGMA table_info("{name}")')]
        count=c.execute(f'SELECT COUNT(*) FROM "{name}"').fetchone()[0]
        out.append({"name": name, "columns": cols, "count": count})
    c.close(); return out
def table_rows(name, limit=500):
    c=_db(); c.row_factory=sqlite3.Row
    names=[r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")]
    if name not in names: c.close(); return None
    rows=[dict(r) for r in c.execute(f'SELECT * FROM "{name}" LIMIT ?', (limit,))]
    c.close(); return rows
def get(k, default):
    c=_db(); r=c.execute("SELECT v FROM kv WHERE k=?", (k,)).fetchone(); c.close()
    return json.loads(r[0]) if r else default
def set(k, v):
    c=_db(); c.execute("INSERT OR REPLACE INTO kv VALUES (?,?)", (k, json.dumps(v))); c.commit(); c.close()
