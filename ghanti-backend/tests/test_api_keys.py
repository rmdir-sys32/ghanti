"""API keys: separate api_keys table, validation on every request.

Validation flow under test: the presented key is hashed (SHA-256),
looked up in api_keys, and only an ACTIVE row (revoked_at empty)
authenticates. Nothing is cached in memory, so a key the user
deletes/revokes in the dashboard fails on the very next request:
MCP, webhook/API calls, text test, wait/answer reads.
"""
import hashlib

from fastapi.testclient import TestClient

import app
import db
from auth.logic import make_jwt
from calls import verification as v

c = TestClient(app.app)


def _restart_migrations():
    """Simulate backend restart: migrations run once at startup."""
    db._migrations_done = False
    db.init_database()


def _verified_user(email):
    """Signed-in + phone-verified user (mocked verification, no call)."""
    c.post("/api/signup", json={"name": "Key User", "email": email, "password": "secret123"})
    phone = "+1202" + str(int(hashlib.sha256(email.encode()).hexdigest(), 16) % 100000000).zfill(8)
    db.save_verified_phone(email, "Key User", phone)
    return {"Authorization": "Bearer " + make_jwt(email)}


def _generate(auth):
    r = c.post("/api/api-keys", json={"label": "Agent key"}, headers=auth)
    assert r.status_code == 200, r.text
    return r.json()


def test_generate_persists_hash_only_tied_to_user_id():
    email = "keys-owner@example.com"
    auth = _verified_user(email)
    made = _generate(auth)
    key = made["key"]
    assert key.startswith("gh_") and made["status"] == "active"
    assert made["masked_key"] == key[:11] + "\u2022" * 4 + key[-4:]
    # Row is in the separate api_keys table, tied to the stable user id.
    user = db.get_user(email)
    assert user["id"] == db.user_id_for_email(email)
    assert made["user_id"] == user["id"] and made["owner_email"] == email
    conn = db._open_database()
    row = conn.execute(
        "SELECT key_hash FROM api_keys WHERE id=?", (made["id"],)).fetchone()
    conn.close()
    assert row[0] == hashlib.sha256(key.encode()).hexdigest()
    assert key not in row[0]
    # Admin console shows the table but hides the hash.
    admin = {"Authorization": "Bearer " + make_jwt("admin@test.com")}
    rows = c.get("/api/data/tables/api_keys", headers=admin).json()["rows"]
    mine = [r for r in rows if r["id"] == made["id"]][0]
    assert mine["key_hash"] == "(hidden)" and mine["user_id"] == user["id"]
    # List: own keys, masked, no hash/plain key anywhere.
    listed = c.get("/api/api-keys", headers=auth).json()["keys"]
    item = [k for k in listed if k["id"] == made["id"]][0]
    assert item["masked_key"] == made["masked_key"]
    assert "key_hash" not in item and key not in str(listed)


def test_valid_key_works_then_deleted_key_fails_everywhere():
    email = "keys-delete@example.com"
    auth = _verified_user(email)
    made = _generate(auth)
    key_auth = {"Authorization": "Bearer " + made["key"]}
    # Valid key: identity, call list, text test, answer route, MCP gate.
    assert v.identity(made["key"]) == email
    assert c.get("/api/calls", headers=key_auth).status_code == 200
    sim = c.post("/api/simulate",
                 json={"summary": "x", "question": "y?",
                       "conversation": "You: yes", "coding_agent_answer": "ok"},
                 headers=key_auth)
    assert sim.status_code == 200, sim.text
    call_id = sim.json()["call_id"]
    assert c.get("/api/calls/" + call_id, headers=key_auth).status_code == 200
    # Last used was stamped by validation.
    item = [k for k in c.get("/api/api-keys", headers=auth).json()["keys"]
            if k["id"] == made["id"]][0]
    assert item["last_used_at"]
    # MCP gate: valid key passes, deleted key gets 401 (one lifespan).
    with TestClient(app.app) as live:
        assert live.post("/mcp/", headers=key_auth).status_code != 401
        # User deletes the key from their end.
        assert c.delete("/api/api-keys/" + made["id"], headers=auth).status_code == 200
        assert live.post("/mcp/", headers=key_auth).status_code == 401
    item = [k for k in c.get("/api/api-keys", headers=auth).json()["keys"]
            if k["id"] == made["id"]][0]
    assert item["status"] == "revoked" and item["revoked_at"]
    # Same key, next request: 401 everywhere, no cache keeps it valid.
    try:
        v.identity(made["key"])
        assert False, "deleted key must not authenticate"
    except Exception as e:
        assert getattr(e, "status_code", None) == 401
    assert c.get("/api/calls", headers=key_auth).status_code == 401
    assert c.get("/api/calls/" + call_id, headers=key_auth).status_code == 401
    assert c.post("/api/calls", json={"summary": "x"}, headers=key_auth).status_code == 401
    assert c.post("/webhook/trigger", json={"summary": "x"}, headers=key_auth).status_code == 401
    assert c.post("/api/simulate", json={"summary": "x"}, headers=key_auth).status_code == 401
    assert c.post("/api/answer", json={"answer": "x", "call_id": call_id},
                  headers=key_auth).status_code == 401
    # Deleting again / wrong key: still rejected.
    assert c.delete("/api/api-keys/" + made["id"], headers=auth).status_code == 404
    wrong = {"Authorization": "Bearer gh_wrong-key-value"}
    assert c.get("/api/calls", headers=wrong).status_code == 401


def test_other_user_cannot_list_or_delete_key():
    alice = _verified_user("keys-alice@example.com")
    bob = _verified_user("keys-bob@example.com")
    made = _generate(alice)
    bob_ids = [k["id"] for k in c.get("/api/api-keys", headers=bob).json()["keys"]]
    assert made["id"] not in bob_ids
    assert c.delete("/api/api-keys/" + made["id"], headers=bob).status_code == 404
    # Alice's key still works; Bob's delete attempt changed nothing.
    assert v.identity(made["key"]) == "keys-alice@example.com"
    # No login / agent key itself cannot manage keys.
    assert TestClient(app.app).get("/api/api-keys").status_code == 401
    key_auth = {"Authorization": "Bearer " + made["key"]}
    assert c.get("/api/api-keys", headers=key_auth).status_code == 401
    assert c.delete("/api/api-keys/" + made["id"], headers=key_auth).status_code == 401
    # Unverified user cannot generate.
    unverified = {"Authorization": "Bearer " + make_jwt("keys-unverified@example.com")}
    assert c.post("/api/api-keys", json={}, headers=unverified).status_code == 403


def test_legacy_kv_key_migrates_and_revoke_sticks():
    email = "keys-legacy@example.com"
    auth = _verified_user(email)
    legacy_key = "gh_legacy-test-key-value"
    digest = hashlib.sha256(legacy_key.encode()).hexdigest()
    db.set("agent-key:" + digest, email)
    _restart_migrations()  # startup migration: kv -> api_keys, kv row removed
    assert db.get("agent-key:" + digest, "") == ""
    assert v.identity(legacy_key) == email
    listed = c.get("/api/api-keys", headers=auth).json()["keys"]
    legacy = [k for k in listed if k["label"] == "Legacy agent key"]
    assert legacy and legacy[0]["status"] == "active"
    assert c.delete("/api/api-keys/" + legacy[0]["id"], headers=auth).status_code == 200
    # Revoked legacy key cannot come back from stale kv storage.
    _restart_migrations()
    assert c.get("/api/calls",
                 headers={"Authorization": "Bearer " + legacy_key}).status_code == 401


def test_legacy_migration_repeated_open_stays_one_row():
    """Re-opening / re-running legacy migration must not duplicate.

    Regression: 14 identical revoked legacy rows in the dashboard.
    Even if a stale kv row reappears after revoke, migration sees
    the hash already in api_keys and inserts nothing.
    """
    email = "keys-legacy-repeat@example.com"
    auth = _verified_user(email)
    legacy_key = "gh_legacy-repeat-test-key"
    digest = hashlib.sha256(legacy_key.encode()).hexdigest()
    # Neon/psycopg: LIKE pattern must escape % as %% or DB open crashes.
    assert "agent-key:%%" in db._PostgresConnection._translate(
        "SELECT k,v FROM kv WHERE k LIKE 'agent-key:%%'")
    db.set("agent-key:" + digest, email)
    for _ in range(3):
        _restart_migrations()  # each restart re-runs migration idempotently
    conn = db._open_database()
    count = conn.execute(
        "SELECT COUNT(*) FROM api_keys WHERE key_hash=?", (digest,)
    ).fetchone()[0]
    conn.close()
    assert count == 1
    legacy = [k for k in c.get("/api/api-keys", headers=auth).json()["keys"]
              if k["label"] == "Legacy agent key"]
    assert len(legacy) == 1 and legacy[0]["status"] == "active"
    # Revoke, then a stale kv row reappears: still one row, revoked.
    assert c.delete("/api/api-keys/" + legacy[0]["id"], headers=auth).status_code == 200
    db.set("agent-key:" + digest, email)
    for _ in range(3):
        _restart_migrations()
    listed = [k for k in c.get("/api/api-keys", headers=auth).json()["keys"]
              if k["label"] == "Legacy agent key"]
    assert len(listed) == 1 and listed[0]["status"] == "revoked"
    assert c.get("/api/calls",
                 headers={"Authorization": "Bearer " + legacy_key}).status_code == 401


def test_existing_duplicate_rows_deduped_revoked_stays_revoked():
    """Old table without UNIQUE: duplicates collapse on DB open.

    Simulates the pre-fix local DB: api_keys recreated without the
    key_hash UNIQUE constraint, holding duplicate legacy rows (one
    active copy, the rest revoked). Opening the DB keeps one row
    (the active copy, earliest created), merges revoked_at so the
    key stays revoked, and adds the owner+hash unique index.
    """
    import psycopg

    email = "keys-duplicates@example.com"
    auth = _verified_user(email)
    legacy_key = "gh_legacy-duplicate-test-key"
    digest = hashlib.sha256(legacy_key.encode()).hexdigest()
    conn = db._open_database()
    conn.execute("DROP TABLE api_keys")
    conn.execute(
        "CREATE TABLE api_keys (id TEXT PRIMARY KEY, user_id TEXT NOT NULL, "
        "owner_email TEXT NOT NULL, key_hash TEXT NOT NULL, "
        "key_prefix TEXT NOT NULL DEFAULT '', "
        "label TEXT NOT NULL DEFAULT 'Agent key', created_at INTEGER NOT NULL, "
        "last_used_at INTEGER, revoked_at INTEGER)"
    )
    rows = [
        # id, created_at, last_used_at, revoked_at
        ("dup-active", 200, 300, None),
        ("dup-revoked-1", 100, 250, 400),
        ("dup-revoked-2", 150, None, 500),
    ]
    for row_id, created_at, last_used_at, revoked_at in rows:
        conn.execute(
            "INSERT INTO api_keys VALUES (?,?,?,?,?,?,?,?,?)",
            (row_id, db.user_id_for_email(email), email, digest,
             "gh_••••legacy", "Legacy agent key",
             created_at, last_used_at, revoked_at),
        )
    conn.commit()
    conn.close()
    for _ in range(3):
        _restart_migrations()  # dedupe + unique index at startup, idempotent
    conn = db._open_database()
    kept = conn.execute(
        "SELECT id, created_at, last_used_at, revoked_at FROM api_keys "
        "WHERE key_hash=?", (digest,),
    ).fetchall()
    assert kept == [("dup-active", 100, 300, 400)]
    # Unique index now blocks a fresh duplicate for this owner+hash.
    try:
        conn.execute(
            "INSERT INTO api_keys VALUES (?,?,?,?,?,?,?,?,NULL)",
            ("dup-new", db.user_id_for_email(email), email, digest,
             "gh_••••legacy", "Legacy agent key", 600, None),
        )
        conn.commit()
        assert False, "duplicate owner+hash insert must fail"
    except psycopg.IntegrityError:
        conn.rollback() if hasattr(conn, "rollback") else None
    conn.close()
    listed = c.get("/api/api-keys", headers=auth).json()["keys"]
    assert len(listed) == 1 and listed[0]["status"] == "revoked"
    assert c.get("/api/calls",
                 headers={"Authorization": "Bearer " + legacy_key}).status_code == 401


def test_api_keys_route_registered_post_generates_unauth_401_not_404():
    """Regression: POST /api/api-keys 404ed on a stale backend process.

    Current code must register the route in app.py's included router:
    authenticated verified POST generates, unauthenticated POST is
    401 (route exists, login required), never 404. The settings
    api_keys flag tells the user their running backend is current.
    """
    # OpenAPI paths include included routers (app.routes keeps them lazy).
    paths = app.app.openapi()["paths"]
    assert "post" in paths["/api/api-keys"]
    assert "get" in paths["/api/api-keys"]
    assert TestClient(app.app).post("/api/api-keys", json={}).status_code == 401
    auth = _verified_user("keys-route@example.com")
    made = _generate(auth)
    assert made["key"].startswith("gh_") and made["status"] == "active"
    settings = c.get("/api/settings", headers=auth).json()
    assert settings["api_keys"] is True and settings["email"]


def test_api_keys_sidebar_section_and_table():
    html = c.get("/ui/dashboard.html").text
    assert 'href="#api-keys"' in html and "ph-key" in html and "API keys" in html
    assert 'id="api-keys" hidden' in html
    for head in ("Key", "Created", "Last used", "Status", "Action"):
        assert f"<th>{head}</th>" in html
    assert "No API keys yet." in html  # empty-state table always shown
    assert 'id="generateApiKey"' in html and "shown once" in html
    assert "method: 'DELETE'" in html or "method:'DELETE'" in html  # delete action wired
    import config
    ui = config.ROOT.parent / "ghanti-ui"
    # PC keeps newer JS as dashboard.txt (rename blocked); repo has dashboard.js.
    js = (ui / "dashboard.txt").read_text() if (ui / "dashboard.txt").exists() else (ui / "dashboard.js").read_text()
    assert "'api-keys'" in js and "loadApiKeys" in js

def test_regular_verified_user_can_run_text_test():
    auth = _verified_user("text-preview-user@example.com")
    response = c.post("/api/simulate", headers=auth, json={
        "summary": "Preview", "question": "Ready?",
        "conversation": "You: Ready?",
        "coding_agent_answer": "Yes",
    })
    assert response.status_code == 200, response.text
    assert response.json()["trace"]


def test_existing_misencoded_key_preview():
    auth = _verified_user("old-preview@example.com")
    broken = "gh_example" + "\u00e2\u20ac\u00a2" * 4 + "abcd"
    db.create_api_key("old-preview@example.com", hashlib.sha256(b"preview").hexdigest(), broken)
    rows = c.get("/api/api-keys", headers=auth).json()["keys"]
    assert rows[0]["masked_key"] == "gh_example" + "\u2022" * 4 + "abcd"
