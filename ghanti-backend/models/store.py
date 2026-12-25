"""Model: SQLite storage."""
import json, sqlite3
from pathlib import Path
DATA = Path(__file__).resolve().parent.parent / "data"; DATA.mkdir(exist_ok=True)
DB = DATA / "ghanti.db"
def _db():
    c = sqlite3.connect(DB); c.execute("CREATE TABLE IF NOT EXISTS kv (k TEXT PRIMARY KEY, v TEXT)"); return c
def get(k, default):
    c=_db(); r=c.execute("SELECT v FROM kv WHERE k=?", (k,)).fetchone(); c.close()
    return json.loads(r[0]) if r else default
def set(k, v):
    c=_db(); c.execute("INSERT OR REPLACE INTO kv VALUES (?,?)", (k, json.dumps(v))); c.commit(); c.close()
