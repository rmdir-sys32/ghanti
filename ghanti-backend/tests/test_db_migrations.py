"""Migrations run once per process, never ALTER on every request.

Regression: _open_database ran CREATE/ALTER TABLE on every store
call, so local + live traffic on one Neon branch queued queries
behind idle-in-transaction sessions holding the users table lock.
"""
import threading
import time

import db


class FakeCursor:
    rowcount = 0

    def fetchall(self):
        return []

    def fetchone(self):
        return None

    def __iter__(self):
        return iter([])


class FakeConnection:
    """Records SQL instead of touching Neon."""

    statements = []
    lock = threading.Lock()

    def __init__(self, url):
        pass

    def execute(self, sql, params=()):
        with FakeConnection.lock:
            FakeConnection.statements.append(sql)
        if "ALTER TABLE" in sql:
            time.sleep(0.01)  # widen the race window
        return FakeCursor()

    def commit(self):
        pass

    def rollback(self):
        pass

    def close(self):
        pass


def _reset(monkeypatch):
    FakeConnection.statements = []
    monkeypatch.setattr(db, "_PostgresConnection", FakeConnection)
    monkeypatch.setattr(db, "_migrations_done", False)


def test_concurrent_open_migrates_once(monkeypatch):
    _reset(monkeypatch)
    threads = [threading.Thread(target=db._open_database) for _ in range(20)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    alters = [s for s in FakeConnection.statements if "ALTER TABLE" in s]
    locks = [s for s in FakeConnection.statements if "advisory" in s]
    # One migration run: fixed ALTER count, not 20x. One advisory lock.
    assert len(alters) == 6, alters
    assert len(locks) == 1
    assert FakeConnection.statements.count("BEGIN") == 1
    assert FakeConnection.statements.count("COMMIT") == 1


def test_open_after_init_runs_no_ddl(monkeypatch):
    _reset(monkeypatch)
    db.init_database()
    FakeConnection.statements = []
    for _ in range(10):
        db._open_database()
    assert FakeConnection.statements == []


def test_failed_migration_rolls_back_and_retries(monkeypatch):
    _reset(monkeypatch)

    class BrokenConnection(FakeConnection):
        def execute(self, sql, params=()):
            if "CREATE TABLE IF NOT EXISTS calls" in sql:
                raise RuntimeError("boom")
            return super().execute(sql, params)

    monkeypatch.setattr(db, "_PostgresConnection", BrokenConnection)
    try:
        db.init_database()
        raise AssertionError("should have raised")
    except RuntimeError:
        pass
    assert "ROLLBACK" in FakeConnection.statements
    assert db._migrations_done is False
    # Next call retries cleanly instead of staying broken.
    monkeypatch.setattr(db, "_PostgresConnection", FakeConnection)
    db.init_database()
    assert db._migrations_done is True
