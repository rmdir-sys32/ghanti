"""Verified phone in users columns, not kv JSON.

Legacy kv verified-phone:<email> rows backfill into
users.phone_number + phone_verified_at at startup migration and are deleted.
No new kv phone writes, no kv fallback read: profile/settings/call
destination all read the columns. Console masks the number.
"""
import asyncio
import base64
import hashlib

import pytest
from fastapi.testclient import TestClient

import app
import db
from auth.logic import make_jwt
from calls import logic, verification as v

PHONE = "+919876543210"


def _restart_migrations():
    """Simulate backend restart: migrations run once at startup."""
    db._migrations_done = False
    db.init_database()


@pytest.fixture
def isolated(monkeypatch):
    """Fresh tables per test in the ephemeral/Neon test Postgres."""
    conn = db._open_database()
    for table in ("calls", "call_traces", "pending_questions",
                  "api_keys", "users", "waitlist", "kv"):
        conn.execute(f'DELETE FROM "{table}"')
    conn.commit(); conn.close()
    monkeypatch.setattr(v, "pending", {})
    monkeypatch.setattr(v, "failed_confirms", {})


def _kv_phone_rows():
    conn = db._open_database()
    rows = conn.execute(
        "SELECT k FROM kv WHERE k LIKE 'verified-phone:%%'").fetchall()
    conn.close()
    return rows


def test_backfill_kv_to_columns_then_delete_idempotent(isolated):
    db.add_user("legacy@example.com", "hash", "")
    db.set("verified-phone:legacy@example.com",
           {"owner_name": "Legacy User", "owner_phone_number": PHONE})
    _restart_migrations()  # startup migration fills columns, deletes kv
    user = db.get_user("legacy@example.com")
    assert user["phone_number"] == PHONE
    assert user["phone_verified_at"]
    assert user["name"] == "Legacy User"
    assert _kv_phone_rows() == []
    # Repeated opens: same values, verified_at does not move.
    again = db.get_user("legacy@example.com")
    assert again["phone_number"] == PHONE
    assert again["phone_verified_at"] == user["phone_verified_at"]
    # Profile/settings read columns; settings shows masked only.
    assert v.profile("legacy@example.com") == {
        "owner_name": "Legacy User", "owner_phone_number": PHONE}
    view = logic.settings_view("legacy@example.com")
    assert view["owner_phone_set"] is True
    assert view["owner_phone_masked"] == "***3210"
    assert PHONE not in str(view)


def test_orphan_kv_row_kept_unread_until_account_exists(isolated):
    # No account yet: row is not deleted (nothing lost) and not read.
    db.set("verified-phone:ghost@example.com",
           {"owner_name": "Ghost", "owner_phone_number": PHONE})
    assert v.profile("ghost@example.com") == {}
    assert len(_kv_phone_rows()) == 1
    # Console masks even the orphan legacy row.
    rows = db.table_rows("kv")
    assert PHONE not in str(rows) and "***3210" in str(rows)
    # After signup, next startup backfills + deletes.
    db.add_user("ghost@example.com", "hash", "Ghost")
    _restart_migrations()
    assert db.get_user("ghost@example.com")["phone_number"] == PHONE
    assert _kv_phone_rows() == []


def test_master_and_otp_save_columns_no_kv_write(isolated, monkeypatch):
    db.add_user("alice@example.com", "hash", "")
    test_code = "master-test-code"
    salt = b"test-salt-123456"
    digest = hashlib.pbkdf2_hmac("sha256", test_code.encode(), salt, 1000)
    monkeypatch.setattr(
        v.config, "MASTER_VERIFICATION_HASH",
        "pbkdf2_sha256$1000$" + base64.b64encode(salt).decode()
        + "$" + base64.b64encode(digest).decode())
    asyncio.run(v.confirm("alice@example.com", test_code, "Alice", PHONE))
    user = db.get_user("alice@example.com")
    assert user["phone_number"] == PHONE and user["phone_verified_at"]
    assert user["name"] == "Alice"
    assert _kv_phone_rows() == []

    # Voice OTP path (Sarvam mocked, no call): same column write.
    db.add_user("bob@example.com", "hash", "")
    for name in ("SARVAM_API_KEY", "SARVAM_ORG_ID", "SARVAM_WORKSPACE_ID",
                 "SARVAM_APP_ID", "SARVAM_CONNECTION_ID",
                 "AGENT_PHONE_NUMBER"):
        monkeypatch.setattr(v.config, name, "test")
    monkeypatch.setattr(v.config, "PUBLIC_BASE_URL",
                        "https://abc.ngrok-free.app")
    monkeypatch.setattr(v.config, "DEMO_CALL_LIMIT", 0)

    async def dial(call, name):
        return {"attempt_id": "mock"}

    monkeypatch.setattr(v.sarvam, "place_sarvam_call", dial)
    asyncio.run(v.start("bob@example.com", "Bob", "+919000000001"))
    code = v.pending["bob@example.com"]["code"]
    asyncio.run(v.confirm("bob@example.com", code))
    assert db.get_user("bob@example.com")["phone_number"] == "+919000000001"
    assert _kv_phone_rows() == []


def test_call_destination_and_console_masking(isolated, monkeypatch):
    db.add_user("caller@example.com", "hash", "Caller")
    db.save_verified_phone("caller@example.com", "Caller", PHONE)
    # Text test uses the column as destination, override rejected.
    auth = {"Authorization": "Bearer " + make_jwt("caller@example.com")}
    client = TestClient(app.app, headers=auth)
    r = client.post("/api/simulate", json={
        "summary": "x", "question": "y?", "conversation": "You: yes",
        "coding_agent_answer": "ok"})
    assert r.status_code == 200, r.text
    assert "verified destination ***3210" in r.json()["trace"][0]["detail"]
    r = client.post("/api/simulate", json={
        "summary": "x", "question": "y?", "conversation": "You: yes",
        "phone_number": "+919000000000"})
    assert r.status_code == 403
    # Super-admin console: users phone masked, hash hidden.
    rows = db.table_rows("users")
    mine = [row for row in rows if row["email"] == "caller@example.com"][0]
    assert mine["phone_number"] == "***3210"
    assert mine["password_hash"] == "(hidden)"
    assert mine["phone_verified_at"]
    assert PHONE not in str(rows)
