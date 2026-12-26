"""Model: SQLite storage, proper tables.

calls/users/waitlist are row-per-record tables. kv stays only for single
values: settings, conditions, pending_question. Old kv JSON for calls/users
is migrated into tables once on first open, kv copy kept as backup.
Transcript stays JSON text inside its column (nested turns).
"""
import json, sqlite3, time
from pathlib import Path
DATA = Path(__file__).resolve().parent.parent / "data"; DATA.mkdir(exist_ok=True)
DB = DATA / "ghanti.db"
CALL_COLS = ["id","created_at","status","summary","question","agent_name","source","event","context","phone_number","attempt_id","user_response","transcript","error","duration"]
def _db():
    c = sqlite3.connect(DB)
    c.execute("CREATE TABLE IF NOT EXISTS kv (k TEXT PRIMARY KEY, v TEXT)")
    c.execute("CREATE TABLE IF NOT EXISTS waitlist (id INTEGER PRIMARY KEY AUTOINCREMENT, email TEXT NOT NULL, joined_at TEXT NOT NULL)")
    sql=c.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='waitlist'").fetchone()[0]
    if "UNIQUE" in sql.upper():
        c.executescript("CREATE TABLE waitlist_new (id INTEGER PRIMARY KEY AUTOINCREMENT, email TEXT NOT NULL, joined_at TEXT NOT NULL); INSERT INTO waitlist_new SELECT * FROM waitlist; DROP TABLE waitlist; ALTER TABLE waitlist_new RENAME TO waitlist;")
    c.execute("""CREATE TABLE IF NOT EXISTS calls (
        id TEXT PRIMARY KEY, created_at INTEGER, status TEXT, summary TEXT,
        question TEXT, agent_name TEXT, source TEXT, event TEXT, context TEXT,
        phone_number TEXT, attempt_id TEXT, user_response TEXT,
        transcript TEXT, error TEXT, duration TEXT)""")
    c.execute("CREATE TABLE IF NOT EXISTS users (email TEXT PRIMARY KEY, password_hash TEXT NOT NULL, created_at INTEGER)")
    _migrate(c)
    return c
def _kv_get(c, k, default):
    r=c.execute("SELECT v FROM kv WHERE k=?", (k,)).fetchone()
    return json.loads(r[0]) if r else default
def _migrate(c):
    if c.execute("SELECT COUNT(*) FROM calls").fetchone()[0]==0:
        for call in _kv_get(c, "calls", []):
            _insert_call(c, call)
    if c.execute("SELECT COUNT(*) FROM users").fetchone()[0]==0:
        for email,u in _kv_get(c, "users", {}).items():
            c.execute("INSERT OR IGNORE INTO users VALUES (?,?,?)", (email, u.get("hash",""), int(time.time())))
    c.commit()
def _insert_call(c, call):
    vals=[]
    for col in CALL_COLS:
        v=call.get(col, "" if col!="created_at" else 0)
        vals.append(json.dumps(v) if col=="transcript" else (str(v) if v is not None else ""))
    c.execute(f"INSERT OR REPLACE INTO calls ({','.join(CALL_COLS)}) VALUES ({','.join('?'*len(CALL_COLS))})", vals)
def load_calls():
    c=_db(); c.row_factory=sqlite3.Row
    rows=[dict(r) for r in c.execute("SELECT * FROM calls ORDER BY created_at DESC, rowid DESC")]
    c.close()
    for r in rows:
        try: r["transcript"]=json.loads(r["transcript"] or "[]")
        except Exception: r["transcript"]=[]
    return rows
def save_calls(calls):
    c=_db(); c.execute("DELETE FROM calls")
    for call in reversed(calls): _insert_call(c, call)
    c.commit(); c.close()
def get_user(email):
    c=_db(); r=c.execute("SELECT email,password_hash FROM users WHERE email=?", (email,)).fetchone(); c.close()
    return {"email":r[0],"hash":r[1]} if r else None
def add_user(email, password_hash):
    c=_db(); cur=c.execute("INSERT OR IGNORE INTO users VALUES (?,?,?)", (email,password_hash,int(time.time()))); c.commit(); n=cur.rowcount; c.close(); return n>0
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
    c.close()
    if name=="users":
        for r in rows: r["password_hash"]="(hidden)"
    return rows
def get(k, default):
    c=_db(); v=_kv_get(c,k,default); c.close(); return v
def set(k, v):
    c=_db(); c.execute("INSERT OR REPLACE INTO kv VALUES (?,?)", (k, json.dumps(v))); c.commit(); c.close()
