"""One-off: copy old local SQLite rows into a Neon branch.

SQLite is dead as a runtime; this script is the only place that still
reads a .db file, to rescue local dev data (users incl. stranger,
verified phones, calls, api_keys, waitlist) into Neon.

Usage (target = Neon production branch; dev and prod share it for now):
  GHANTI_ENV=dev DATABASE_URL=<production branch pooled URL> \
      python migrate_to_neon.py data/ghanti-dev.db
DATABASE_URL_UNPOOLED, if set, is used instead for the copy.

Idempotent, safe to re-run: primary-key rows ON CONFLICT DO NOTHING,
users fill only empty name/id/phone fields, api_keys one row per
owner+hash, waitlist/call_traces skipped if an identical row exists,
kv upserted (dead pending_question slot skipped) then legacy
verified-phone/agent-key rows migrated into users/api_keys and
deleted. Revoked api_keys are skipped: only active keys migrate,
so old duplicate revoked legacy rows cannot pollute production. Prints counts before/after only, never
the connection string, phone numbers or password hashes.
"""

import os
import sqlite3
import sys

import db

TABLES = ("users", "calls", "api_keys", "call_traces",
          "pending_questions", "kv", "waitlist")


def _source_rows(source, table):
    """Rows of one source table, [] if the old file lacks it."""
    exists = source.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name=?",
        (table,)).fetchone()
    if not exists:
        return []
    return [dict(row) for row in source.execute(f'SELECT * FROM "{table}"')]


def migrate(sqlite_path):
    """Copy every Ghanti table from one old SQLite file into Neon."""
    source = sqlite3.connect(sqlite_path)
    source.row_factory = sqlite3.Row
    target = db._open_database()  # creates tables/migrations if missing
    counts = {}
    for table in TABLES:
        rows = _source_rows(source, table)
        before = target.execute(
            f'SELECT COUNT(*) FROM "{table}"').fetchone()[0]
        for row in rows:
            if table == "api_keys" and row.get("revoked_at"):
                continue  # revoked keys stay dead, do not migrate
            if table == "kv" and row.get("k") == "pending_question":
                continue  # dead global slot, per-call table replaced it
            columns = [c for c in row if c != "event"]
            if table in ("waitlist", "call_traces"):
                columns = [c for c in columns if c != "id"]  # serial ids
            if table == "waitlist" and target.execute(
                    "SELECT id FROM waitlist WHERE email=? AND joined_at=?",
                    (row.get("email"), row.get("joined_at"))).fetchone():
                continue  # identical signup already copied
            if table == "call_traces" and target.execute(
                    "SELECT id FROM call_traces WHERE call_id=? AND "
                    "created_at=? AND step=? AND detail=?",
                    (row.get("call_id"), row.get("created_at"),
                     row.get("step"), row.get("detail"))).fetchone():
                continue
            placeholders = ",".join("?" * len(columns))
            conflict = {
                "calls": " ON CONFLICT (id) DO NOTHING",
                # Fill only empty fields: never overwrite a newer
                # Neon name/phone with stale local values.
                "users": (
                    " ON CONFLICT (email) DO UPDATE SET "
                    "name=CASE WHEN users.name IS NULL OR users.name='' "
                    "THEN EXCLUDED.name ELSE users.name END, "
                    "id=CASE WHEN users.id IS NULL OR users.id='' "
                    "THEN EXCLUDED.id ELSE users.id END, "
                    "phone_number=CASE WHEN users.phone_number IS NULL "
                    "OR users.phone_number='' THEN EXCLUDED.phone_number "
                    "ELSE users.phone_number END, "
                    "phone_verified_at=COALESCE(users.phone_verified_at, "
                    "EXCLUDED.phone_verified_at)"),
                "api_keys": " ON CONFLICT DO NOTHING",
                "pending_questions": " ON CONFLICT (call_id) DO NOTHING",
                "kv": " ON CONFLICT (k) DO UPDATE SET v=EXCLUDED.v",
            }.get(table, "")
            target.execute(
                f'INSERT INTO "{table}" ({",".join(columns)}) '
                f'VALUES ({placeholders}){conflict}',
                tuple(row[c] for c in columns),
            )
        target.commit()
        after = target.execute(
            f'SELECT COUNT(*) FROM "{table}"').fetchone()[0]
        counts[table] = (before, after, f"source {len(rows)}")
    # Legacy kv phone/agent-key rows just copied: move into
    # users/api_keys columns/tables and delete, same as DB open.
    db._migrate_verified_phones(target)
    db._migrate_legacy_agent_keys(target)
    target.commit()
    target.close()
    source.close()
    return counts


if __name__ == "__main__":
    if os.getenv("DATABASE_URL_UNPOOLED"):
        db.DATABASE_URL = os.environ["DATABASE_URL_UNPOOLED"]
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    for table, (before, after, note) in migrate(sys.argv[1]).items():
        print(f"{table}: {before} -> {after} ({note})")
