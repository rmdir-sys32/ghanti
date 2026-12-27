"""Database: all Ghanti storage in one file (Neon Postgres or SQLite).

DATABASE_URL set -> Neon Postgres (psycopg, pooled URL for app traffic).
No DATABASE_URL -> local SQLite dev/prod files, same tables either way.

What is stored where:
- calls    one row per phone call (summary, status, owner's spoken
           reply, transcript, owner_email). This is the call history;
           each user only ever sees rows with their own owner_email.
- users    one row per account (email + password hash, never plain text).
- waitlist one row per waitlist signup from the landing page.
- call_traces one row per real step that actually ran for a call
           (trigger, Sarvam request/response, webhook, tool calls,
           text-test turns, errors), in order, with timestamp. This
           is the trace shown in the dashboard, saved in the DB so
           it is still there after a restart, for text tests and
           real calls alike. Same {step, detail} shape as before,
           plus created_at.
- api_keys one row per personal agent/API key: user_id + owner_email,
           SHA-256 key_hash only (never the plain key), masked prefix,
           label, created/last-used/revoked times. Auth hashes the
           presented key and looks for an active row on every request,
           so deleting/revoking a key stops it immediately (no cache).
- kv       single values that do not need their own table: owner
           settings. Values are stored as JSON text.
- pending_questions one row per call: the owner's unanswered mid-call
           question and the coding agent's answer when it arrives.

The transcript stays JSON text inside its column because it is a nested
list of conversation turns, not flat fields worth separate columns.

Table and column names are the saved-data format: do not rename them.
"""

import hashlib
import json
import sqlite3
import time
import uuid
from pathlib import Path

import config

# Database file chosen in config.py: GHANTI_ENV=dev|prod swaps between
# data/ghanti-dev.db and data/ghanti-prod.db, same schema either way.
DATABASE_PATH = config.DATABASE_PATH
DATABASE_URL = config.DATABASE_URL
IS_POSTGRES = bool(DATABASE_URL)


class _PostgresConnection:
    """Thin wrapper so the SQL below runs on Postgres unchanged.

    Translates the few SQLite-isms used here: ? placeholders,
    INSERT OR REPLACE / OR IGNORE, AUTOINCREMENT. Everything else
    (TEXT/INTEGER/REAL columns, ON CONFLICT) is standard SQL.
    """

    def __init__(self, url):
        import psycopg

        self._conn = psycopg.connect(url, connect_timeout=15)

    @staticmethod
    def _translate(sql):
        sql = sql.replace("INTEGER PRIMARY KEY AUTOINCREMENT", "BIGSERIAL PRIMARY KEY")
        if sql.startswith("INSERT OR REPLACE INTO calls"):
            sql = sql.replace("INSERT OR REPLACE INTO calls", "INSERT INTO calls")
            sql += " ON CONFLICT (id) DO UPDATE SET " + ", ".join(
                f"{c}=EXCLUDED.{c}" for c in CALL_COLUMNS if c != "id"
            )
        elif sql.startswith("INSERT OR REPLACE INTO pending_questions"):
            sql = sql.replace(
                "INSERT OR REPLACE INTO pending_questions",
                "INSERT INTO pending_questions",
            ) + " ON CONFLICT (call_id) DO UPDATE SET id=EXCLUDED.id, question=EXCLUDED.question, answer=EXCLUDED.answer, created_at=EXCLUDED.created_at"
        elif sql.startswith("INSERT OR REPLACE INTO kv"):
            sql = sql.replace("INSERT OR REPLACE INTO kv", "INSERT INTO kv")
            sql += " ON CONFLICT (k) DO UPDATE SET v=EXCLUDED.v"
        elif sql.startswith("INSERT OR IGNORE INTO api_keys"):
            sql = sql.replace("INSERT OR IGNORE INTO api_keys", "INSERT INTO api_keys")
            # No conflict target: works with the fresh-table UNIQUE
            # (key_hash) and with the owner+hash unique index added
            # to older tables that were created without UNIQUE.
            sql += " ON CONFLICT DO NOTHING"
        elif sql.startswith("INSERT OR IGNORE INTO users"):
            sql = sql.replace("INSERT OR IGNORE INTO users", "INSERT INTO users")
            sql += " ON CONFLICT (email) DO NOTHING"
        return sql.replace("?", "%s")

    def execute(self, sql, params=()):
        return self._conn.execute(self._translate(sql), tuple(params))

    def commit(self):
        self._conn.commit()

    def close(self):
        self._conn.close()

# Column order of the calls table, used when inserting a call dict.
CALL_COLUMNS = [
    "id",
    "created_at",
    "status",
    "summary",
    "question",
    "agent_name",
    "source",
    "context",
    "phone_number",
    "attempt_id",
    "user_response",
    "transcript",
    "error",
    "duration",
    "owner_email",
]


def user_id_for_email(email):
    """Stable user id for an email: uuid5, same on every database."""
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "ghanti:" + str(email).strip().lower()))


def _dedupe_api_keys(connection):
    """Collapse duplicate api_keys rows: one per owner + key_hash.

    Older local tables could be created without UNIQUE(key_hash), so
    re-running the legacy kv migration inserted the same legacy key
    again on every open (the 14 identical revoked legacy rows).
    Keep the active row if one exists, else the earliest; merge the
    earliest created_at, latest last_used_at, and any revoked_at
    (revoking any copy revokes the key, so a duplicate can never
    resurrect a deleted key). Runs before the unique index below.
    """
    duplicate_groups = connection.execute(
        "SELECT lower(owner_email), key_hash FROM api_keys "
        "GROUP BY lower(owner_email), key_hash HAVING COUNT(*) > 1"
    ).fetchall()
    for owner_email, key_hash in duplicate_groups:
        rows = connection.execute(
            "SELECT id, created_at, last_used_at, revoked_at FROM api_keys "
            "WHERE lower(owner_email)=? AND key_hash=?",
            (owner_email, key_hash),
        ).fetchall()
        # Active first, then earliest: that row survives.
        rows.sort(key=lambda row: (row[3] is not None, row[1] or 0, row[0]))
        keeper = rows[0]
        created_at = min(row[1] for row in rows if row[1] is not None)
        last_used = [row[2] for row in rows if row[2] is not None]
        revoked = [row[3] for row in rows if row[3] is not None]
        connection.execute(
            "UPDATE api_keys SET created_at=?, last_used_at=?, revoked_at=? "
            "WHERE id=?",
            (
                created_at,
                max(last_used) if last_used else None,
                min(revoked) if revoked else None,
                keeper[0],
            ),
        )
        for duplicate in rows[1:]:
            connection.execute(
                "DELETE FROM api_keys WHERE id=?", (duplicate[0],)
            )


def _migrate_legacy_agent_keys(connection):
    """Move old kv agent-key hashes into api_keys, then remove kv rows.

    Old shape: kv key "agent-key:<sha256(key)>" -> JSON owner email.
    Idempotent: a hash already in api_keys (active or revoked) is
    never inserted again, and the kv row is deleted after, so a
    later revoke in api_keys can never be undone by stale kv and
    re-opening the database cannot duplicate the legacy row.
    """
    rows = connection.execute(
        # %% : psycopg placeholder escape on Neon, still a
        # LIKE wildcard on SQLite. A single % breaks Neon.
        "SELECT k,v FROM kv WHERE k LIKE 'agent-key:%%'"
    ).fetchall()
    for kv_key, kv_value in rows:
        try:
            owner = str(json.loads(kv_value)).strip().lower()
        except Exception:
            owner = ""
        key_hash = kv_key.removeprefix("agent-key:")
        already_migrated = key_hash and connection.execute(
            "SELECT id FROM api_keys WHERE key_hash=?", (key_hash,)
        ).fetchone()
        if owner and key_hash and not already_migrated:
            connection.execute(
                "INSERT OR IGNORE INTO api_keys "
                "(id,user_id,owner_email,key_hash,key_prefix,label,created_at,last_used_at,revoked_at) "
                "VALUES (?,?,?,?,?,?,?,?,NULL)",
                (
                    uuid.uuid4().hex,
                    user_id_for_email(owner),
                    owner,
                    key_hash,
                    "gh_••••legacy",
                    "Legacy agent key",
                    int(time.time()),
                    None,
                ),
            )
        connection.execute("DELETE FROM kv WHERE k=?", (kv_key,))


def _open_database():
    """Open the database and make sure every table exists.

    Runs on every store call: simple and safe at this scale, and it
    means a fresh deploy needs no separate setup step.
    """
    if IS_POSTGRES:
        connection = _PostgresConnection(DATABASE_URL)
    else:
        connection = sqlite3.connect(DATABASE_PATH)
    connection.execute("CREATE TABLE IF NOT EXISTS kv (k TEXT PRIMARY KEY, v TEXT)")
    connection.execute(
        "CREATE TABLE IF NOT EXISTS waitlist (id INTEGER PRIMARY KEY AUTOINCREMENT, email TEXT NOT NULL, joined_at TEXT NOT NULL)"
    )
    if not IS_POSTGRES:
        waitlist_table_sql = connection.execute(
            "SELECT sql FROM sqlite_master WHERE type='table' AND name='waitlist'"
        ).fetchone()[0]
        if "UNIQUE" in waitlist_table_sql.upper():
            # Old waitlist tables made email UNIQUE, so joining twice crashed.
            # Rebuild the table without that rule, keeping every existing row.
            connection.executescript(
                "CREATE TABLE waitlist_new (id INTEGER PRIMARY KEY AUTOINCREMENT, email TEXT NOT NULL, joined_at TEXT NOT NULL); INSERT INTO waitlist_new SELECT * FROM waitlist; DROP TABLE waitlist; ALTER TABLE waitlist_new RENAME TO waitlist;"
            )
    connection.execute("""CREATE TABLE IF NOT EXISTS calls (
        id TEXT PRIMARY KEY, created_at INTEGER, status TEXT, summary TEXT,
        question TEXT, agent_name TEXT, source TEXT, context TEXT,
        phone_number TEXT, attempt_id TEXT, user_response TEXT,
        transcript TEXT, error TEXT, duration TEXT,
        owner_email TEXT DEFAULT '')""")
    connection.execute(
        "CREATE TABLE IF NOT EXISTS users (email TEXT PRIMARY KEY, password_hash TEXT NOT NULL, created_at INTEGER, name TEXT DEFAULT '', id TEXT DEFAULT '')"
    )
    # Signup name + stable user id columns for older databases.
    # id is uuid5(email): stable per account, same before/after signup,
    # so api_keys.user_id always ties to the same user row.
    if IS_POSTGRES:
        connection.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS name TEXT DEFAULT ''")
        connection.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS id TEXT DEFAULT ''")
    else:
        user_columns = [row[1] for row in connection.execute("PRAGMA table_info(users)")]
        if "name" not in user_columns:
            connection.execute("ALTER TABLE users ADD COLUMN name TEXT DEFAULT ''")
        if "id" not in user_columns:
            connection.execute("ALTER TABLE users ADD COLUMN id TEXT DEFAULT ''")
    for (user_email,) in connection.execute(
        "SELECT email FROM users WHERE id IS NULL OR id=''"
    ).fetchall():
        connection.execute(
            "UPDATE users SET id=? WHERE email=?",
            (user_id_for_email(user_email), user_email),
        )
    connection.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS idx_users_id ON users(id)"
    )
    # Personal agent/API keys: separate persistent table, hash only.
    # revoked_at set = deleted from the user's end: the row stays for
    # audit/status, but auth only accepts rows with revoked_at empty.
    connection.execute("""CREATE TABLE IF NOT EXISTS api_keys (
        id TEXT PRIMARY KEY, user_id TEXT NOT NULL, owner_email TEXT NOT NULL,
        key_hash TEXT NOT NULL UNIQUE, key_prefix TEXT NOT NULL DEFAULT '',
        label TEXT NOT NULL DEFAULT 'Agent key', created_at INTEGER NOT NULL,
        last_used_at INTEGER, revoked_at INTEGER)""")
    connection.execute(
        "CREATE INDEX IF NOT EXISTS idx_api_keys_owner ON api_keys(owner_email, created_at)"
    )
    # Older tables may lack UNIQUE(key_hash) (CREATE TABLE IF NOT
    # EXISTS never adds it later), which let legacy migration insert
    # duplicates. Collapse existing duplicates first, then enforce
    # one row per owner + hash with a unique index (SQLite + Neon).
    _dedupe_api_keys(connection)
    connection.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS idx_api_keys_owner_hash "
        "ON api_keys(lower(owner_email), key_hash)"
    )
    _migrate_legacy_agent_keys(connection)
    # Call owner column for databases created before per-user call
    # logs. Legacy rows (no owner) go to the first configured admin
    # so the original owner keeps their history; with no admin
    # configured they stay ownerless and hidden from normal users
    # (super-admin console still shows every row).
    if IS_POSTGRES:
        connection.execute("ALTER TABLE calls ADD COLUMN IF NOT EXISTS owner_email TEXT DEFAULT ''")
    else:
        call_columns = [row[1] for row in connection.execute("PRAGMA table_info(calls)")]
        if "owner_email" not in call_columns:
            connection.execute("ALTER TABLE calls ADD COLUMN owner_email TEXT DEFAULT ''")
    if config.ADMIN_EMAILS:
        connection.execute(
            "UPDATE calls SET owner_email=? WHERE owner_email IS NULL OR owner_email=''",
            (sorted(config.ADMIN_EMAILS)[0],),
        )
    # Trace table: created if missing, so dev and prod DBs both get it
    # on first open (migration-safe, old rows untouched).
    connection.execute(
        "CREATE TABLE IF NOT EXISTS call_traces (id INTEGER PRIMARY KEY AUTOINCREMENT, call_id TEXT NOT NULL, created_at REAL NOT NULL, step TEXT NOT NULL, detail TEXT NOT NULL)"
    )
    connection.execute(
        "CREATE INDEX IF NOT EXISTS idx_call_traces_call ON call_traces(call_id, id)"
    )
    # Per-call pending mid-call questions (one row per call, not one
    # global slot that a second call could overwrite).
    connection.execute(
        "CREATE TABLE IF NOT EXISTS pending_questions (call_id TEXT PRIMARY KEY, id TEXT NOT NULL, question TEXT NOT NULL, answer TEXT NOT NULL DEFAULT '', created_at INTEGER NOT NULL)"
    )
    # Legacy event column from the removed event/conditions design.
    if IS_POSTGRES:
        connection.execute("ALTER TABLE calls DROP COLUMN IF EXISTS event")
    else:
        call_columns = [row[1] for row in connection.execute("PRAGMA table_info(calls)")]
        if "event" in call_columns:
            connection.execute("ALTER TABLE calls DROP COLUMN event")
    connection.commit()
    return connection


def _table_names(connection):
    """All user table names, either database."""
    if IS_POSTGRES:
        return [
            row[0]
            for row in connection.execute(
                "SELECT table_name FROM information_schema.tables WHERE table_schema='public' ORDER BY table_name"
            )
        ]
    return [
        row[0]
        for row in connection.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
        )
    ]


def _column_names(connection, table_name):
    """Column names of one table, in order, either database."""
    if IS_POSTGRES:
        return [
            row[0]
            for row in connection.execute(
                "SELECT column_name FROM information_schema.columns WHERE table_schema='public' AND table_name=? ORDER BY ordinal_position",
                (table_name,),
            )
        ]
    return [row[1] for row in connection.execute(f'PRAGMA table_info("{table_name}")')]


def _read_key_value(connection, key, default_value):
    """Read one JSON value from the kv table, or return the default."""
    row = connection.execute("SELECT v FROM kv WHERE k=?", (key,)).fetchone()
    return json.loads(row[0]) if row else default_value



def _insert_call_row(connection, call):
    """Insert (or replace) one call dict as a row in the calls table."""
    column_values = []
    for column_name in CALL_COLUMNS:
        value = call.get(column_name, "" if column_name != "created_at" else 0)
        if column_name == "transcript":
            # Transcript is a nested list, so store it as JSON text.
            column_values.append(json.dumps(value))
        else:
            column_values.append(str(value) if value is not None else "")
    connection.execute(
        f"INSERT OR REPLACE INTO calls ({','.join(CALL_COLUMNS)}) VALUES ({','.join('?' * len(CALL_COLUMNS))})",
        column_values,
    )


def load_calls(owner_email=None):
    """Return calls as dicts, newest first, transcript decoded.

    With owner_email, only that user's calls (the dashboard/MCP
    view). Without it, every call: internal use only (demo-limit
    count, active-call guard, Sarvam webhook matching, admin
    console reads tables directly).
    """
    connection = _open_database()
    if owner_email:
        cursor = connection.execute(
            "SELECT " + ",".join(CALL_COLUMNS)
            + " FROM calls WHERE lower(owner_email)=? ORDER BY created_at DESC",
            (str(owner_email).strip().lower(),),
        )
        trace_rows = connection.execute(
            "SELECT call_id,created_at,step,detail FROM call_traces "
            "WHERE call_id IN (SELECT id FROM calls WHERE lower(owner_email)=?) ORDER BY id",
            (str(owner_email).strip().lower(),),
        )
    else:
        cursor = connection.execute(
            "SELECT " + ",".join(CALL_COLUMNS) + " FROM calls ORDER BY created_at DESC"
        )
        trace_rows = connection.execute(
            "SELECT call_id,created_at,step,detail FROM call_traces ORDER BY id"
        )
    rows = [dict(zip(CALL_COLUMNS, row)) for row in cursor]
    traces = {}
    for call_id, created_at, step, detail in trace_rows:
        traces.setdefault(call_id, []).append(
            {"created_at": created_at, "step": step, "detail": detail}
        )
    connection.close()
    for row in rows:
        try:
            row["transcript"] = json.loads(row["transcript"] or "[]")
        except Exception:
            # A damaged transcript should not break the whole history.
            row["transcript"] = []
        row["trace"] = traces.get(row["id"], [])
    return rows


def add_trace(call_id, step, detail):
    """Append one real trace step for a call, saved in the DB at once.

    Called as each step actually runs (not rebuilt later), so the
    dashboard trace is what really happened, in order, and survives
    a backend restart. Detail is plain text, stored in full; callers
    must not put secrets or full phone numbers in it.
    """
    if not call_id:
        return None
    event = {
        "call_id": str(call_id),
        "created_at": time.time(),
        "step": str(step),
        "detail": str(detail),
    }
    connection = _open_database()
    connection.execute(
        "INSERT INTO call_traces(call_id,created_at,step,detail) VALUES (?,?,?,?)",
        (event["call_id"], event["created_at"], event["step"], event["detail"]),
    )
    connection.commit()
    connection.close()
    return event


def load_trace(call_id):
    """Return the saved trace steps for one call, oldest first."""
    connection = _open_database()
    rows = connection.execute(
        "SELECT created_at,step,detail FROM call_traces WHERE call_id=? ORDER BY id",
        (str(call_id),),
    ).fetchall()
    connection.close()
    return [
        {"created_at": row[0], "step": row[1], "detail": row[2]} for row in rows
    ]


def save_call(call):
    """Insert or update exactly one call row; other rows untouched.

    An update that does not carry owner_email (webhook/ask paths)
    keeps the owner already saved, never blanks it.
    """
    connection = _open_database()
    call = {k: v for k, v in call.items() if k != "trace"}
    if not call.get("owner_email"):
        row = connection.execute(
            "SELECT owner_email FROM calls WHERE id=?", (str(call.get("id", "")),)
        ).fetchone()
        if row and row[0]:
            call["owner_email"] = row[0]
    _insert_call_row(connection, call)
    connection.commit()
    connection.close()


def delete_call(call_id, owner_email=None):
    """Delete one call with its trace and pending question.

    With owner_email, only that user's call can be deleted; another
    user's call looks exactly like a missing one. Returns True if
    the call existed and was deleted. Trace/pending rows go first
    so no orphan rows are left pointing at a deleted call.
    """
    connection = _open_database()
    if owner_email:
        row = connection.execute(
            "SELECT id FROM calls WHERE id=? AND lower(owner_email)=?",
            (str(call_id), str(owner_email).strip().lower()),
        ).fetchone()
        if not row:
            connection.close()
            return False
    connection.execute("DELETE FROM pending_questions WHERE call_id=?", (str(call_id),))
    connection.execute("DELETE FROM call_traces WHERE call_id=?", (str(call_id),))
    cursor = connection.execute("DELETE FROM calls WHERE id=?", (str(call_id),))
    connection.commit()
    deleted = cursor.rowcount > 0
    connection.close()
    return deleted


def set_pending_question(call_id, question):
    """Park one call's mid-call question; returns its pending record."""
    import uuid

    pending = {
        "id": uuid.uuid4().hex,
        "call_id": str(call_id),
        "question": question,
        "answer": "",
        "created_at": int(time.time()),
    }
    connection = _open_database()
    connection.execute(
        "INSERT OR REPLACE INTO pending_questions VALUES (?,?,?,?,?)",
        (pending["call_id"], pending["id"], question, "", pending["created_at"]),
    )
    connection.commit()
    connection.close()
    return pending


def get_pending_question(call_id):
    """Return one call's pending question record, or None."""
    connection = _open_database()
    row = connection.execute(
        "SELECT call_id,id,question,answer,created_at FROM pending_questions WHERE call_id=?",
        (str(call_id),),
    ).fetchone()
    connection.close()
    if not row:
        return None
    return {"call_id": row[0], "id": row[1], "question": row[2], "answer": row[3], "created_at": row[4]}


def answer_pending_question(answer, call_id="", owner_email=None):
    """Save the coding agent's answer for one call; return its record.

    With no call_id, answers the newest unanswered question (the MCP
    tool may not know it); with one, only that call can be answered.
    With owner_email, only that user's calls can be answered.
    """
    connection = _open_database()
    if owner_email:
        # Join calls so only this owner's pending questions can match.
        owner_join = " JOIN calls ON calls.id=pending_questions.call_id"
        owner_filter = " AND lower(calls.owner_email)=?"
        owner_params = (str(owner_email).strip().lower(),)
    else:
        owner_join = owner_filter = ""
        owner_params = ()
    if call_id:
        row = connection.execute(
            "SELECT pending_questions.call_id FROM pending_questions" + owner_join
            + " WHERE pending_questions.call_id=? AND pending_questions.answer=''" + owner_filter,
            (str(call_id),) + owner_params,
        ).fetchone()
    else:
        row = connection.execute(
            "SELECT pending_questions.call_id FROM pending_questions" + owner_join
            + " WHERE pending_questions.answer=''" + owner_filter
            + " ORDER BY pending_questions.created_at DESC LIMIT 1",
            owner_params,
        ).fetchone()
    if not row:
        connection.close()
        return None
    connection.execute(
        "UPDATE pending_questions SET answer=? WHERE call_id=?", (answer, row[0])
    )
    connection.commit()
    connection.close()
    return get_pending_question(row[0])


def get_user(email):
    """Return {"id", "email", "hash", "name"} for an account, or None."""
    connection = _open_database()
    row = connection.execute(
        "SELECT email,password_hash,name,id FROM users WHERE email=?", (email,)
    ).fetchone()
    connection.close()
    if not row:
        return None
    return {
        "id": row[3] or user_id_for_email(row[0]),
        "email": row[0],
        "hash": row[1],
        "name": row[2] or "",
    }


def add_user(email, password_hash, name=""):
    """Create an account with its signup name. False if email exists."""
    connection = _open_database()
    cursor = connection.execute(
        "INSERT OR IGNORE INTO users (email,password_hash,created_at,name,id) VALUES (?,?,?,?,?)",
        (email, password_hash, int(time.time()), name, user_id_for_email(email)),
    )
    connection.commit()
    inserted_row_count = cursor.rowcount
    connection.close()
    return inserted_row_count > 0


API_KEY_COLUMNS = [
    "id", "user_id", "owner_email", "key_hash", "key_prefix",
    "label", "created_at", "last_used_at", "revoked_at",
]


def _api_key_view(row):
    """Public shape of an api_keys row: masked key, never the hash."""
    item = dict(zip(API_KEY_COLUMNS, row))
    item.pop("key_hash", None)
    item["masked_key"] = item.pop("key_prefix")
    item["status"] = "revoked" if item["revoked_at"] else "active"
    return item


def create_api_key(owner_email, key_hash, key_prefix, label="Agent key"):
    """Store one new key hash for this user; return its public row."""
    owner = str(owner_email).strip().lower()
    record_id = uuid.uuid4().hex
    connection = _open_database()
    connection.execute(
        "INSERT INTO api_keys (id,user_id,owner_email,key_hash,key_prefix,label,created_at,last_used_at,revoked_at) "
        "VALUES (?,?,?,?,?,?,?,?,NULL)",
        (
            record_id,
            user_id_for_email(owner),
            owner,
            key_hash,
            key_prefix,
            (label or "Agent key").strip()[:80] or "Agent key",
            int(time.time()),
            None,
        ),
    )
    connection.commit()
    row = connection.execute(
        "SELECT " + ",".join(API_KEY_COLUMNS) + " FROM api_keys WHERE id=?",
        (record_id,),
    ).fetchone()
    connection.close()
    return _api_key_view(row)


def list_api_keys(owner_email):
    """This user's keys only, newest first, masked (no hash/plain)."""
    connection = _open_database()
    rows = connection.execute(
        "SELECT " + ",".join(API_KEY_COLUMNS)
        + " FROM api_keys WHERE lower(owner_email)=? ORDER BY created_at DESC, id DESC",
        (str(owner_email).strip().lower(),),
    ).fetchall()
    connection.close()
    return [_api_key_view(row) for row in rows]


def revoke_api_key(owner_email, key_record_id):
    """Delete/revoke one of this user's keys. False if not theirs.

    Sets revoked_at; from the next request on, auth finds no active
    row for that key hash and rejects it. No cache to invalidate.
    """
    connection = _open_database()
    cursor = connection.execute(
        "UPDATE api_keys SET revoked_at=? WHERE id=? AND lower(owner_email)=? "
        "AND (revoked_at IS NULL)",
        (int(time.time()), str(key_record_id), str(owner_email).strip().lower()),
    )
    connection.commit()
    revoked = cursor.rowcount > 0
    connection.close()
    return revoked


def authenticate_api_key(presented_key):
    """Validate a presented key on every request; owner email or None.

    Hash the presented key, look for an ACTIVE api_keys row with that
    hash, stamp last_used_at, return its owner. Deleted/revoked key
    = no active row = None, immediately. Nothing is cached in memory.
    """
    key_hash = hashlib.sha256(str(presented_key).encode()).hexdigest()
    connection = _open_database()
    row = connection.execute(
        "SELECT id,owner_email FROM api_keys WHERE key_hash=? AND revoked_at IS NULL",
        (key_hash,),
    ).fetchone()
    if not row:
        connection.close()
        return None
    connection.execute(
        "UPDATE api_keys SET last_used_at=? WHERE id=?",
        (int(time.time()), row[0]),
    )
    connection.commit()
    connection.close()
    return row[1]


def add_waitlist(email, joined_at):
    """Add one waitlist signup. Duplicate emails are allowed."""
    connection = _open_database()
    connection.execute(
        "INSERT INTO waitlist(email,joined_at) VALUES (?,?)", (email, joined_at)
    )
    connection.commit()
    connection.close()
    return True


def tables():
    """List every table with its columns and row count (admin console)."""
    connection = _open_database()
    table_names = _table_names(connection)
    table_summaries = []
    for table_name in table_names:
        column_names = _column_names(connection, table_name)
        row_count = connection.execute(
            f'SELECT COUNT(*) FROM "{table_name}"'
        ).fetchone()[0]
        table_summaries.append(
            {"name": table_name, "columns": column_names, "count": row_count}
        )
    connection.close()
    return table_summaries


def table_rows(table_name, limit=500):
    """Return rows of one table for the admin console, or None.

    The name is checked against the real table list first: it is put
    directly into the SQL string, so only known table names may pass.
    Password hashes are hidden even here.
    """
    connection = _open_database()
    if table_name not in _table_names(connection):
        connection.close()
        return None
    column_names = _column_names(connection, table_name)
    rows = [
        dict(zip(column_names, row))
        for row in connection.execute(
            f'SELECT {",".join(column_names)} FROM "{table_name}" LIMIT ?', (limit,)
        )
    ]
    connection.close()
    if table_name == "users":
        for row in rows:
            row["password_hash"] = "(hidden)"
    if table_name == "api_keys":
        for row in rows:
            row["key_hash"] = "(hidden)"
    return rows


def get(key, default_value):
    """Read a single saved value by name from the kv table.

    Used by feature logic for owner settings.
    Example: store.get("settings", {}) returns the saved settings
    dict, or {} if none were saved yet. The short name is kept because
    callers already use it; think of it as "get_setting_value".
    """
    connection = _open_database()
    value = _read_key_value(connection, key, default_value)
    connection.close()
    return value


def set(key, value):
    """Save a single value by name into the kv table, as JSON.

    Example: store.set("settings", {...}) saves owner settings. The short
    name is kept because callers already use it; think of it as
    "set_setting_value".
    """
    connection = _open_database()
    connection.execute(
        "INSERT OR REPLACE INTO kv VALUES (?,?)", (key, json.dumps(value))
    )
    connection.commit()
    connection.close()
