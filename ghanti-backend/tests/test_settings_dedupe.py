"""Repeated /api/settings fix: no polling, one shared request.

Screenshot bug: dashboard.js polled settings+calls every 5s while
the inline dashboard.html tour fetched /api/settings again, so
requests piled up pending. Backend also opened ~4 Neon connections
per settings GET. These tests pin: no interval, single-flight +
cache in main JS, inline fallback only when main JS is missing,
15s settings timeout, one-connection backend snapshot (mocked).
"""
import os
import sys
import time
from pathlib import Path

os.environ.setdefault("DATABASE_URL", "postgresql://test:test@localhost/test")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

UI = Path(__file__).resolve().parents[2] / "ghanti-ui"
_src = UI / "dashboard.txt"
DASH_JS = (_src if _src.exists() else UI / "dashboard.js").read_text(encoding="utf-8")
DASH_HTML = (UI / "dashboard.html").read_text(encoding="utf-8")


def test_no_polling_interval():
    # Active-operation refresh is allowed while the page is visible.
    assert "if (document.hidden) return" in DASH_JS
    assert DASH_JS.count("setInterval") == 1
    assert "setInterval" not in DASH_HTML


def test_settings_single_flight_and_cache():
    assert "window.ghantiMainLoaded = true" in DASH_JS
    assert "async function loadSettings(force = false)" in DASH_JS
    assert "if (settingsPromise)" in DASH_JS
    assert "settingsCache" in DASH_JS and "< 30000" in DASH_JS
    assert "api('settings', null, 15000)" in DASH_JS  # 15s timeout
    assert "window.loadGhantiSettings = loadSettings" in DASH_JS
    # Mutations refresh fresh; plain load() dedupes.
    assert "load(true)" in DASH_JS


def test_inline_fallback_only_when_main_missing():
    # Inline verify/tour-auto must not duplicate main dashboard.js.
    assert "if (!window.ghantiMainLoaded) window.verifyAction" in DASH_HTML
    assert "else if (!window.ghantiMainLoaded) window.startGhantiTour(false)" in DASH_HTML
    # Tour uses the shared loader; direct fetch is fallback-only, 15s.
    assert "window.loadGhantiSettings" in DASH_HTML
    assert DASH_HTML.count("/api/settings") == 1
    assert "15000" in DASH_HTML
    # Inline helpers never override main JS versions.
    assert "window.setBusy = window.setBusy ||" in DASH_HTML
    assert "window.fetchWithTimeout = window.fetchWithTimeout ||" in DASH_HTML


def test_api_keys_list_single_flight():
    assert "__apiKeysPromise" in DASH_HTML
    assert "loadApiKeys(true)" in DASH_HTML  # generate/delete refresh


class _FakeCursor:
    def __init__(self, row):
        self._row = row

    def fetchone(self):
        return self._row


class _FakeConnection:
    """Counts queries; small delay so timing is measurable."""

    def __init__(self):
        self.queries = []
        self.closed = False

    def execute(self, sql, params=()):
        self.queries.append(sql)
        time.sleep(0.01)
        if "FROM users" in sql:
            return _FakeCursor(("a@test.com", "Asha", "+919999999999"))
        if "COUNT(*)" in sql:
            return _FakeCursor((3,))
        raise AssertionError(sql)

    def close(self):
        self.closed = True


def test_settings_snapshot_one_connection_no_ddl():
    import db

    opened = []
    fake = _FakeConnection()

    def fake_open():
        opened.append(1)
        return fake

    original = db._open_database
    db._open_database = fake_open
    try:
        start = time.perf_counter()
        snap = db.settings_snapshot("A@Test.com")
        elapsed = time.perf_counter() - start
    finally:
        db._open_database = original
    assert opened == [1]  # one Neon connection, was ~4
    assert fake.closed
    assert len(fake.queries) == 2
    assert not any(
        word in sql.upper()
        for sql in fake.queries
        for word in ("ALTER", "CREATE", "DROP")
    )  # no migration/DDL per request
    assert snap["name"] == "Asha"
    assert snap["phone_number"].endswith("9999")
    assert snap["calls_used"] == 3  # actual placed project calls only
    assert elapsed < 1.0  # mocked timing: 2 queries, no pile-up
