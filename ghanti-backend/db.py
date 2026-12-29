"""Database: all Ghanti storage in Neon Postgres only.

DATABASE_URL is required (config.py fails startup without it).
Use a dedicated development database locally; the production
DATABASE_URL belongs only on the production server. GHANTI_ENV is
only a label. SQLite is dead.

What is stored where:
- calls    one row per phone call (summary, status, owner's spoken
           reply, transcript, owner_email). This is the call history;
           each user only ever sees rows with their own owner_email.
- users    one row per account (email + password hash, never plain
           text, signup name, verified phone_number + phone_verified_at).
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
- oauth_clients/codes/tokens  ChatGPT OAuth clients, one-use codes,
           and access/refresh tokens; secrets/codes/tokens hashed only.
- kv       legacy single values only; no call counter or limit.
           Legacy verified-phone/agent-key rows are migrated into
           users/api_keys on open and deleted; no new phone writes here.
- pending_questions one row per call: the owner's unanswered mid-call
           question and the coding agent's answer when it arrives.

The transcript stays JSON text inside its column because it is a nested
list of conversation turns, not flat fields worth separate columns.

Table and column names are the saved-data format: do not rename them.
"""

import hashlib
import json
import threading
import time
import uuid
from pathlib import Path

import config

DATABASE_URL = config.DATABASE_URL
IS_POSTGRES = True  # Neon only; kept for migrate_to_neon.py checks.


class _PostgresConnection:
    """Thin wrapper so the SQL below runs on Postgres unchanged.

    Translates the few shorthand forms used here: ? placeholders,
    INSERT OR REPLACE / OR IGNORE, AUTOINCREMENT. Everything else
    (TEXT/INTEGER/REAL columns, ON CONFLICT) is standard SQL.
    """

    def __init__(self, url):
        import psycopg

        self._conn = psycopg.connect(url, connect_timeout=15, autocommit=True)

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

    def rollback(self):
        self._conn.rollback()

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
        # A single % breaks psycopg on Neon.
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
                    "gh_Ã¢â‚¬Â¢Ã¢â‚¬Â¢Ã¢â‚¬Â¢Ã¢â‚¬Â¢legacy",
                    "Legacy agent key",
                    int(time.time()),
                    None,
                ),
            )
        connection.execute("DELETE FROM kv WHERE k=?", (kv_key,))



def _migrate_verified_phones(connection):
    """Move legacy kv verified-phone rows into users columns, then delete.

    Old shape: kv key "verified-phone:<email>" -> JSON
    {owner_name, owner_phone_number}. Runs on every DB open, so it
    must be idempotent: a row is deleted only after its phone is in
    users.phone_number, and an already-filled column (newer verify)
    is never overwritten by stale kv. Rows whose account does not
    exist yet are left untouched (not read anywhere) so nothing is
    lost; a later open, after signup, backfills and deletes them.
    phone_verified_at for backfilled rows is the migration time,
    the original verify time was never stored in kv.
    """
    rows = connection.execute(
        # %% escape: see _migrate_legacy_agent_keys.
        "SELECT k,v FROM kv WHERE k LIKE 'verified-phone:%%'"
    ).fetchall()
    for kv_key, kv_value in rows:
        owner = kv_key.removeprefix("verified-phone:").strip().lower()
        try:
            saved = json.loads(kv_value)
            phone = str(saved.get("owner_phone_number", "")).strip()
            name = str(saved.get("owner_name", "")).strip()
        except Exception:
            continue  # Damaged row: leave it, never crash DB open.
        if not owner or not phone:
            continue
        user = connection.execute(
            "SELECT name, phone_number FROM users WHERE lower(email)=?",
            (owner,),
        ).fetchone()
        if not user:
            continue  # No account yet: keep row, backfill later.
        if not user[1]:
            connection.execute(
                "UPDATE users SET phone_number=?, "
                "phone_verified_at=COALESCE(phone_verified_at, ?), "
                "name=CASE WHEN name IS NULL OR name='' THEN ? ELSE name END "
                "WHERE lower(email)=?",
                (phone, int(time.time()), name, owner),
            )
        connection.execute("DELETE FROM kv WHERE k=?", (kv_key,))


# Migrations run ONCE per process, not on every request. ALTER TABLE
# on every DB open queued behind idle-in-transaction sessions when
# local + live hit the same Neon branch at once (queries piled up
# waiting on the users table lock). A Postgres advisory lock also
# serialises local vs VM processes migrating at the same moment.
_migrations_done = False
_migrations_lock = threading.Lock()
_MIGRATION_LOCK_KEY = 727272  # arbitrary fixed key, Ghanti only


def _run_migrations(connection):
    """Create/upgrade every table. Caller holds locks + transaction."""
    connection.execute("""CREATE TABLE IF NOT EXISTS verification_daily (
        destination_hash TEXT PRIMARY KEY, attempted_on DATE NOT NULL
    )""")
    connection.execute("CREATE TABLE IF NOT EXISTS kv (k TEXT PRIMARY KEY, v TEXT)")
    connection.execute(
        "CREATE TABLE IF NOT EXISTS waitlist (id INTEGER PRIMARY KEY AUTOINCREMENT, email TEXT NOT NULL, joined_at TEXT NOT NULL)"
    )
    connection.execute("""CREATE TABLE IF NOT EXISTS calls (
        id TEXT PRIMARY KEY, created_at INTEGER, status TEXT, summary TEXT,
        question TEXT, agent_name TEXT, source TEXT, context TEXT,
        phone_number TEXT, attempt_id TEXT, user_response TEXT,
        transcript TEXT, error TEXT, duration TEXT,
        owner_email TEXT DEFAULT '')""")
    connection.execute(
        "CREATE TABLE IF NOT EXISTS users (email TEXT PRIMARY KEY, password_hash TEXT NOT NULL, created_at INTEGER, name TEXT DEFAULT '', id TEXT DEFAULT '', phone_number TEXT DEFAULT '', phone_verified_at INTEGER)"
    )
    # Signup name + stable user id columns for older databases.
    # id is uuid5(email): stable per account, same before/after signup,
    # so api_keys.user_id always ties to the same user row.
    connection.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS name TEXT DEFAULT ''")
    connection.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS id TEXT DEFAULT ''")
    connection.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS phone_number TEXT DEFAULT ''")
    connection.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS phone_verified_at INTEGER")
    # Password reset bumps token_version to revoke old JWT sessions.
    connection.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS token_version INTEGER DEFAULT 0")
    # Forgot-password tokens: SHA-256 hash only, expiry, single use.
    connection.execute("""CREATE TABLE IF NOT EXISTS password_reset_tokens (
        token_hash TEXT PRIMARY KEY, user_email TEXT NOT NULL,
        expires_at INTEGER NOT NULL, created_at INTEGER NOT NULL,
        used_at INTEGER)""")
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
    # Verified phone lives in users columns now, not kv JSON.
    _migrate_verified_phones(connection)
    connection.execute("""CREATE TABLE IF NOT EXISTS phone_claims (
        phone TEXT PRIMARY KEY, account TEXT NOT NULL
    )""")
    connection.execute("""INSERT INTO phone_claims (phone, account)
        SELECT phone_number, lower(email) FROM users
        WHERE phone_number <> ''
        ORDER BY phone_verified_at, email ON CONFLICT DO NOTHING""",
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
    # one row per owner + hash with a unique index on Neon.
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
    connection.execute("ALTER TABLE calls ADD COLUMN IF NOT EXISTS owner_email TEXT DEFAULT ''")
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
    # OAuth 2.1 for ChatGPT MCP: dynamically registered clients,
    # one-use PKCE codes, opaque access/refresh tokens. Only hashes
    # of client secrets, codes, and tokens are stored.
    connection.execute("""CREATE TABLE IF NOT EXISTS oauth_clients (
        client_id TEXT PRIMARY KEY, client_secret_hash TEXT DEFAULT '',
        client_name TEXT DEFAULT '', redirect_uris TEXT NOT NULL,
        grant_types TEXT NOT NULL, response_types TEXT NOT NULL,
        scope TEXT NOT NULL, token_endpoint_auth_method TEXT NOT NULL,
        created_at INTEGER NOT NULL)""")
    connection.execute("""CREATE TABLE IF NOT EXISTS oauth_codes (
        code_hash TEXT PRIMARY KEY, client_id TEXT NOT NULL,
        user_email TEXT NOT NULL, redirect_uri TEXT NOT NULL,
        scope TEXT NOT NULL, resource TEXT NOT NULL,
        code_challenge TEXT NOT NULL, expires_at INTEGER NOT NULL,
        used_at INTEGER)""")
    connection.execute("""CREATE TABLE IF NOT EXISTS oauth_tokens (
        token_hash TEXT PRIMARY KEY, kind TEXT NOT NULL,
        client_id TEXT NOT NULL, user_email TEXT NOT NULL,
        scope TEXT NOT NULL, resource TEXT NOT NULL,
        expires_at INTEGER NOT NULL, created_at INTEGER NOT NULL,
        revoked_at INTEGER)""")
    connection.execute(
        "CREATE INDEX IF NOT EXISTS idx_oauth_tokens_user "
        "ON oauth_tokens(user_email, kind, expires_at)")
    # Legacy event column from the removed event/conditions design.
    connection.execute("ALTER TABLE calls DROP COLUMN IF EXISTS event")


def init_database():
    """Run migrations once at startup (advisory-locked, one txn).

    Safe to call again: after the first success in this process it
    is a no-op. On failure the transaction rolls back clean and the
    next call retries. Other processes (local + VM) wait on the
    advisory lock instead of colliding on ALTER TABLE.
    """
    global _migrations_done
    if _migrations_done:
        return
    with _migrations_lock:
        if _migrations_done:
            return
        connection = _PostgresConnection(DATABASE_URL)
        try:
            connection.execute("BEGIN")
            connection.execute(
                "SELECT pg_advisory_xact_lock(?)", (_MIGRATION_LOCK_KEY,)
            )
            _run_migrations(connection)
            connection.execute("COMMIT")
        except Exception:
            try:
                connection.execute("ROLLBACK")
            except Exception:
                pass
            raise
        finally:
            connection.close()
        _migrations_done = True


def _open_database():
    """Open a plain connection. No DDL here: migrations ran once."""
    init_database()
    return _PostgresConnection(DATABASE_URL)


def _table_names(connection):
    """All user table names in Neon Postgres."""
    return [
        row[0]
        for row in connection.execute(
            "SELECT table_name FROM information_schema.tables WHERE table_schema='public' ORDER BY table_name"
        )
    ]


def _column_names(connection, table_name):
    """Column names of one table, in order (Neon Postgres)."""
    return [
        row[0]
        for row in connection.execute(
            "SELECT column_name FROM information_schema.columns WHERE table_schema='public' AND table_name=? ORDER BY ordinal_position",
            (table_name,),
        )
    ]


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
    view). Without it, every call: internal use only (actual-call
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


def reserve_verification_call(destination_hash):
    """Atomically allow one provider attempt per destination per Indian calendar day."""
    connection = _open_database()
    try:
        cursor = connection.execute("""
            INSERT INTO verification_daily (destination_hash, attempted_on)
            VALUES (?, (CURRENT_TIMESTAMP AT TIME ZONE 'Asia/Kolkata')::date)
            ON CONFLICT (destination_hash) DO UPDATE SET attempted_on = EXCLUDED.attempted_on
            WHERE verification_daily.attempted_on < EXCLUDED.attempted_on
        """, (destination_hash,))
        connection.commit()
        return cursor.rowcount == 1
    finally:
        connection.close()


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


def settings_snapshot(owner):
    """One connection for /api/settings: user + actual-call count.

    Was ~4 Neon connections per request (profile, display name,
    every call + trace just to count actual calls),
    repeated every 5s by dashboard polling. No DDL here:
    migrations run once at startup (init_database).
    """
    connection = _open_database()
    try:
        row = None
        if owner:
            row = connection.execute(
                "SELECT email,name,phone_number FROM users WHERE lower(email)=?",
                (str(owner).strip().lower(),),
            ).fetchone()
        actual = connection.execute(
            "SELECT COUNT(*) FROM calls "
            "WHERE attempt_id<>'' AND status<>'dry_run'"
        ).fetchone()[0]
    finally:
        connection.close()
    return {
        "email": row[0] if row else (owner or ""),
        "name": (row[1] or "") if row else "",
        "phone_number": (row[2] or "") if row else "",
        "calls_used": int(actual or 0),
    }


def get_user(email):
    """Return account dict incl. verified phone columns, or None."""
    connection = _open_database()
    row = connection.execute(
        "SELECT email,password_hash,name,id,phone_number,phone_verified_at,token_version "
        "FROM users WHERE lower(email)=?",
        (str(email).strip().lower(),),
    ).fetchone()
    connection.close()
    if not row:
        return None
    return {
        "id": row[3] or user_id_for_email(row[0]),
        "email": row[0],
        "hash": row[1],
        "name": row[2] or "",
        "phone_number": row[4] or "",
        "phone_verified_at": row[5],
        "token_version": int(row[6] or 0),
    }


class PhoneAlreadyUsed(Exception):
    pass


def phone_used_elsewhere(email, phone):
    connection = _open_database()
    try:
        return bool(connection.execute(
            "SELECT 1 FROM phone_claims WHERE phone=? AND account<>?",
            (phone, email.strip().lower()),
        ).fetchone())
    finally:
        connection.close()


def save_verified_phone(email, name, phone_number):
    """Save verified name+phone in users columns. False if no account.

    This is the only phone write path: no kv phone rows are created,
    and any legacy kv row for this user is removed in the same write.
    """
    owner = str(email).strip().lower()
    connection = _open_database()
    try:
        connection.execute("BEGIN")
        claim = connection.execute("""
            INSERT INTO phone_claims (phone, account) VALUES (?, ?)
            ON CONFLICT (phone) DO UPDATE SET account=EXCLUDED.account
            WHERE phone_claims.account=EXCLUDED.account
        """, (phone_number, owner))
        if not claim.rowcount:
            raise PhoneAlreadyUsed()
        cursor = connection.execute(
            "UPDATE users SET name=?, phone_number=?, phone_verified_at=? "
            "WHERE lower(email)=?",
            (name, phone_number, int(time.time()), owner),
        )
        if cursor.rowcount:
            connection.execute(
                "DELETE FROM kv WHERE k=?", ("verified-phone:" + owner,)
            )
        if cursor.rowcount:
            connection.execute("COMMIT")
            return True
        return False
    finally:
        connection.close()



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
    item["masked_key"] = item.pop("key_prefix").replace("\u00e2\u20ac\u00a2" * 4, "\u2022" * 4)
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


def create_oauth_client(client):
    """Store one dynamically registered OAuth client (secret hashed)."""
    connection = _open_database()
    connection.execute(
        "INSERT INTO oauth_clients (client_id,client_secret_hash,client_name,"
        "redirect_uris,grant_types,response_types,scope,"
        "token_endpoint_auth_method,created_at) VALUES (?,?,?,?,?,?,?,?,?)",
        (client["client_id"], client["client_secret_hash"],
         client["client_name"], json.dumps(client["redirect_uris"]),
         json.dumps(client["grant_types"]), json.dumps(client["response_types"]),
         client["scope"], client["token_endpoint_auth_method"],
         int(time.time())))
    connection.commit()
    connection.close()


def get_oauth_client(client_id):
    """Return one OAuth client dict, or None."""
    connection = _open_database()
    row = connection.execute(
        "SELECT client_id,client_secret_hash,client_name,redirect_uris,"
        "grant_types,response_types,scope,token_endpoint_auth_method "
        "FROM oauth_clients WHERE client_id=?", (str(client_id),)).fetchone()
    connection.close()
    if not row:
        return None
    return {
        "client_id": row[0], "client_secret_hash": row[1] or "",
        "client_name": row[2] or "", "redirect_uris": json.loads(row[3]),
        "grant_types": json.loads(row[4]), "response_types": json.loads(row[5]),
        "scope": row[6], "token_endpoint_auth_method": row[7],
    }


def create_oauth_code(code):
    """Store one hashed, short-lived authorization code."""
    connection = _open_database()
    connection.execute(
        "INSERT INTO oauth_codes (code_hash,client_id,user_email,redirect_uri,"
        "scope,resource,code_challenge,expires_at,used_at) "
        "VALUES (?,?,?,?,?,?,?,?,NULL)",
        (code["code_hash"], code["client_id"], code["user_email"],
         code["redirect_uri"], code["scope"], code["resource"],
         code["code_challenge"], code["expires_at"]))
    connection.commit()
    connection.close()


def consume_oauth_code(code_hash):
    """Atomically mark a code used once and return it, or None."""
    connection = _open_database()
    cursor = connection.execute(
        "UPDATE oauth_codes SET used_at=? WHERE code_hash=? AND used_at IS NULL",
        (int(time.time()), str(code_hash)))
    row = None
    if cursor.rowcount:
        row = connection.execute(
            "SELECT client_id,user_email,redirect_uri,scope,resource,"
            "code_challenge,expires_at FROM oauth_codes WHERE code_hash=?",
            (str(code_hash),)).fetchone()
    connection.commit()
    connection.close()
    if not row:
        return None
    return dict(zip(
        ("client_id", "user_email", "redirect_uri", "scope", "resource",
         "code_challenge", "expires_at"), row))


def create_oauth_token(token):
    """Store one hashed access or refresh token with expiry."""
    connection = _open_database()
    connection.execute(
        "INSERT INTO oauth_tokens (token_hash,kind,client_id,user_email,scope,"
        "resource,expires_at,created_at,revoked_at) VALUES (?,?,?,?,?,?,?,?,NULL)",
        (token["token_hash"], token["kind"], token["client_id"],
         token["user_email"], token["scope"], token["resource"],
         token["expires_at"], int(time.time())))
    connection.commit()
    connection.close()


def get_oauth_token(token_hash, kind):
    """Return a live token row by hash + kind, or None."""
    connection = _open_database()
    row = connection.execute(
        "SELECT client_id,user_email,scope,resource,expires_at "
        "FROM oauth_tokens WHERE token_hash=? AND kind=? AND revoked_at IS NULL",
        (str(token_hash), str(kind))).fetchone()
    connection.close()
    if not row:
        return None
    return dict(zip(
        ("client_id", "user_email", "scope", "resource", "expires_at"), row))


def consume_oauth_token(token_hash, kind):
    """Atomically revoke a refresh token for rotation; return it or None."""
    connection = _open_database()
    cursor = connection.execute(
        "UPDATE oauth_tokens SET revoked_at=? WHERE token_hash=? AND kind=? "
        "AND revoked_at IS NULL",
        (int(time.time()), str(token_hash), str(kind)))
    row = None
    if cursor.rowcount:
        row = connection.execute(
            "SELECT client_id,user_email,scope,resource,expires_at "
            "FROM oauth_tokens WHERE token_hash=?", (str(token_hash),)).fetchone()
    connection.commit()
    connection.close()
    if not row:
        return None
    return dict(zip(
        ("client_id", "user_email", "scope", "resource", "expires_at"), row))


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
            phone = str(row.get("phone_number") or "")
            row["phone_number"] = ("***" + phone[-4:]) if phone else ""
    if table_name == "kv":
        for row in rows:
            # Orphan legacy phone rows (account not created yet) must
            # not show the full number in the console either.
            if str(row.get("k", "")).startswith("verified-phone:"):
                try:
                    saved = json.loads(row.get("v") or "{}")
                    phone = str(saved.get("owner_phone_number", ""))
                    saved["owner_phone_number"] = ("***" + phone[-4:]) if phone else ""
                    row["v"] = json.dumps(saved)
                except Exception:
                    row["v"] = "[hidden]"
    if table_name == "api_keys":
        for row in rows:
            row["key_hash"] = "(hidden)"
    if table_name in ("oauth_clients", "oauth_codes", "oauth_tokens", "password_reset_tokens"):
        for row in rows:
            for field in ("client_secret_hash", "code_hash", "token_hash"):
                if field in row:
                    row[field] = "(hidden)"
    return rows


def get(key, default_value):
    """Read a single saved value by name from the kv table.

    Used by feature logic for owner settings.
    Example: store.get("example_key", 0) returns the saved value,
    or 0 if none was saved yet. The short name is kept because
    callers already use it; think of it as "get_setting_value".
    """
    connection = _open_database()
    value = _read_key_value(connection, key, default_value)
    connection.close()
    return value


def set(key, value):
    """Save a single value by name into the kv table, as JSON.

    Example: store.set("example_key", 3) saves the value. The short
    name is kept because callers already use it; think of it as
    "set_setting_value".
    """
    connection = _open_database()
    connection.execute(
        "INSERT OR REPLACE INTO kv VALUES (?,?)", (key, json.dumps(value))
    )
    connection.commit()
    connection.close()


def create_password_reset_token(owner_email, token_hash, expires_at):
    """Store a hashed reset token; older unused ones are spent."""
    connection = _open_database()
    try:
        connection.execute(
            "UPDATE password_reset_tokens SET used_at=? "
            "WHERE lower(user_email)=?::text AND used_at IS NULL",
            (int(time.time()), owner_email.strip().lower()))
        connection.execute(
            "INSERT INTO password_reset_tokens "
            "(token_hash,user_email,expires_at,created_at) VALUES (?,?,?,?)",
            (token_hash, owner_email.strip().lower(), int(expires_at),
             int(time.time())))
        connection.commit()
    finally:
        connection.close()


def consume_password_reset_token(token_hash):
    """Spend a reset token once; return owner email or None.

    Unknown, expired and already-used tokens all return None, so
    the API can answer with one message for every bad link.
    """
    connection = _open_database()
    try:
        cursor = connection.execute(
            "UPDATE password_reset_tokens SET used_at=? "
            "WHERE token_hash=? AND used_at IS NULL AND expires_at>=?",
            (int(time.time()), token_hash, int(time.time())))
        if not cursor.rowcount:
            connection.rollback()
            return None
        row = connection.execute(
            "SELECT user_email FROM password_reset_tokens WHERE token_hash=?",
            (token_hash,)).fetchone()
        connection.commit()
        return row[0] if row else None
    finally:
        connection.close()


def update_password_and_revoke_sessions(owner_email, password_hash):
    """Set a new password and sign out other sessions. False if no user.

    Bumping token_version invalidates old JWTs; OAuth tokens are
    revoked too. Personal API keys keep working on purpose.
    """
    connection = _open_database()
    try:
        cursor = connection.execute(
            "UPDATE users SET password_hash=?, "
            "token_version=COALESCE(token_version,0)+1 WHERE lower(email)=?::text",
            (password_hash, owner_email.strip().lower()))
        if not cursor.rowcount:
            connection.rollback()
            return False
        connection.execute(
            "UPDATE oauth_tokens SET revoked_at=? "
            "WHERE lower(user_email)=?::text AND revoked_at IS NULL",
            (int(time.time()), owner_email.strip().lower()))
        connection.execute(
            "UPDATE password_reset_tokens SET used_at=? "
            "WHERE lower(user_email)=?::text AND used_at IS NULL",
            (int(time.time()), owner_email.strip().lower()))
        connection.commit()
        return True
    finally:
        connection.close()
