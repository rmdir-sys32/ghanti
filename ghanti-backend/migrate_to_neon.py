"""Copy existing SQLite rows into Neon Postgres, once.

Usage (direct/unpooled URL preferred for migrations):
  DATABASE_URL_UNPOOLED=postgresql://... python migrate_to_neon.py data/ghanti-prod.db

Idempotent: primary-key rows are inserted ON CONFLICT DO NOTHING,
kv values are upserted, waitlist rows are only copied when the
target waitlist is empty (they have no natural key, duplicates kept).
Prints row counts before/after. Never prints the connection string.
"""

import os
import sqlite3
import sys

import db


def migrate(sqlite_path):
    """Copy every Ghanti table from one SQLite file into Postgres."""
    if not db.IS_POSTGRES:
        raise SystemExit("Set DATABASE_URL (or DATABASE_URL_UNPOOLED) first.")
    source = sqlite3.connect(sqlite_path)
    source.row_factory = sqlite3.Row
    target = db._open_database()  # creates tables if missing
    counts = {}
    for table in ("calls", "users", "call_traces", "pending_questions", "kv", "waitlist"):
        rows = [dict(row) for row in source.execute(f'SELECT * FROM "{table}"')]
        before = target.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0]
        if table == "waitlist" and before:
            counts[table] = (before, before, "skipped, target not empty")
            continue
        for row in rows:
            columns = [c for c in row if c != "event"]
            if table in ("waitlist", "call_traces"):
                columns = [c for c in columns if c != "id"]  # serial ids
            placeholders = ",".join("?" * len(columns))
            conflict = {
                "calls": " ON CONFLICT (id) DO NOTHING",
                "users": " ON CONFLICT (email) DO NOTHING",
                "pending_questions": " ON CONFLICT (call_id) DO NOTHING",
                "kv": " ON CONFLICT (k) DO UPDATE SET v=EXCLUDED.v",
            }.get(table, "")
            target.execute(
                f'INSERT INTO "{table}" ({",".join(columns)}) VALUES ({placeholders}){conflict}',
                tuple(row[c] for c in columns),
            )
        target.commit()
        after = target.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0]
        counts[table] = (before, after, f"source {len(rows)}")
    target.close()
    source.close()
    return counts


if __name__ == "__main__":
    if os.getenv("DATABASE_URL_UNPOOLED"):
        db.DATABASE_URL = os.environ["DATABASE_URL_UNPOOLED"]
        db.IS_POSTGRES = True
    for table, (before, after, note) in migrate(sys.argv[1]).items():
        print(f"{table}: {before} -> {after} ({note})")
