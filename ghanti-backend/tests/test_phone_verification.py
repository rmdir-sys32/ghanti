import base64
import hashlib
import time
import pytest
from fastapi.testclient import TestClient
from app import app
from auth.logic import make_jwt
from calls import verification as v

@pytest.fixture
def account(monkeypatch):
    records = {}
    monkeypatch.setattr(v.db, "get", lambda key, default: records.get(key, default))
    monkeypatch.setattr(v.db, "set", records.__setitem__)
    # Verified phone lives in users columns: real rows, reset per test
    # so a previous test's verified number cannot leak into this one.
    conn = v.db._open_database()
    conn.execute("DELETE FROM phone_claims")
    conn.execute("DELETE FROM verification_daily")
    conn.commit(); conn.close()
    # These tests exercise OTP validation independently of the daily limit.
    monkeypatch.setattr(v.db, "reserve_verification_call", lambda _: True)
    for owner in ("alice", "bob", "stranger"):
        v.db.add_user(owner, "test-hash", "")
        conn = v.db._open_database()
        conn.execute("UPDATE users SET name='', phone_number='', "
                     "phone_verified_at=NULL WHERE email=?", (owner,))
        conn.commit(); conn.close()
    monkeypatch.setattr(v, "pending", {})
    monkeypatch.setattr(v, "failed_confirms", {})
    for name in ("SARVAM_API_KEY","SARVAM_ORG_ID","SARVAM_WORKSPACE_ID",
                 "SARVAM_APP_ID","SARVAM_CONNECTION_ID","AGENT_PHONE_NUMBER"):
        monkeypatch.setattr(v.config, name, "test")
    monkeypatch.setattr(v.config, "PUBLIC_BASE_URL", "https://abc.ngrok-free.app")
    async def dial(call, name):
        return {"attempt_id":"mock"}
    monkeypatch.setattr(v.sarvam, "place_sarvam_call", dial)
    return TestClient(app,headers={"Authorization":"Bearer "+make_jwt("alice")}), records

phone = "+919876543210"

def start(client,number=phone):
    return client.post("/api/settings",json={"owner_name":"Alice","owner_phone_number":number})

def confirm(client,code):
    return client.post("/api/settings/verify",json={"code":code})

def test_verify_then_use_key(account):
    c, records = account
    assert start(c).status_code == 200 and records == {}  # no counter
    assert c.post("/api/settings/agent-key").status_code == 403
    assert c.post("/webhook/trigger",json={"summary":"hello","phone_number":phone}).status_code==403
    code=v.pending["alice"]["code"]
    assert c.post("/api/settings/verify",json={"code":code},headers={"Authorization":"Bearer "+make_jwt("bob")}).status_code==400
    assert confirm(c,code).status_code==200
    assert v.profile("alice")["owner_phone_number"]==phone
    assert not v.profile("bob")
    assert confirm(c,code).status_code==400
    key=c.post("/api/settings/agent-key").json()["key"]
    assert v.identity(key)=="alice" and key not in str(records)
    assert c.post("/webhook/trigger",json={"summary":"hello","phone_number":"+919000000000"},headers={"Authorization":"Bearer "+key}).status_code==403

def test_expiry_retries_and_validation(account):
    c, records=account
    assert start(c,"bad").status_code==400
    assert start(c).status_code==200
    # No request limit: immediate re-request always allowed.
    assert start(c).status_code==200
    code=v.pending["alice"]["code"]
    for _ in range(5):
        assert confirm(c,"bad").status_code==400
    assert confirm(c,code).status_code==400
    # Tries exhausted for that code, but a new request still works.
    assert start(c).status_code==200
    v.pending["alice"]["expires"]=time.monotonic()-1
    assert confirm(c,v.pending["alice"]["code"]).status_code==400
    assert phone not in str(records)

def test_provider_failure(account,monkeypatch):
    c, records=account
    async def dry(*args): return {"dry_run":True}
    monkeypatch.setattr(v.sarvam,"place_sarvam_call",dry)
    assert start(c).status_code==503
    assert not records and not v.pending
    assert TestClient(app).post("/mcp/").status_code==401

def test_master_code_no_call_no_counter(account,monkeypatch):
    c, records = account
    test_code = "master-test-code"
    salt = b"test-salt-123456"
    digest = hashlib.pbkdf2_hmac("sha256", test_code.encode(), salt, 1000)
    monkeypatch.setattr(v.config, "MASTER_VERIFICATION_HASH",
        "pbkdf2_sha256$1000$" + base64.b64encode(salt).decode() + "$" + base64.b64encode(digest).decode())
    dials = []
    async def dial(call, name):
        dials.append(call)
        return {"attempt_id":"mock"}
    monkeypatch.setattr(v.sarvam, "place_sarvam_call", dial)
    body = {"code":test_code,"owner_name":"Alice","owner_phone_number":phone}
    assert TestClient(app).post("/api/settings/verify",json=body).status_code==401
    assert confirm(c,"wrong-code").status_code==400
    assert c.post("/api/settings/verify",json={**body,"owner_phone_number":"bad"}).status_code==400
    assert c.post("/api/settings/verify",json={**body,"owner_name":"  "}).status_code==400
    assert not records and not dials
    # No pending OTP, no call requested first: master code saves directly.
    assert c.post("/api/settings/verify",json=body).status_code==200
    assert v.profile("alice")=={"owner_name":"Alice","owner_phone_number":phone}
    assert not records and not dials
    # Also works while a voice OTP is pending, and updates name + number.
    assert start(c).status_code==200 and len(dials)==1
    updated = {**body,"owner_name":"Alice Updated","owner_phone_number":"+919000000001"}
    assert c.post("/api/settings/verify",json=updated).status_code==200
    assert v.profile("alice")["owner_phone_number"]=="+919000000001"
    assert not v.pending and len(dials)==1

def test_master_code_empty_saved_name_no_pending(account,monkeypatch):
    # Exact reported case: saved owner_name empty, phone not set, no
    # pending OTP call, name + phone supplied in the Settings form.
    c, records = account
    # Fixture reset alice: name empty, phone columns empty.
    test_code = "master-test-code"
    salt = b"test-salt-123456"
    digest = hashlib.pbkdf2_hmac("sha256", test_code.encode(), salt, 1000)
    monkeypatch.setattr(v.config, "MASTER_VERIFICATION_HASH",
        "pbkdf2_sha256$1000$" + base64.b64encode(salt).decode() + "$" + base64.b64encode(digest).decode())
    settings = c.get("/api/settings").json()
    assert settings["owner_phone_set"] is False
    assert settings["master_verification"] is True
    assert settings["email"] == "alice"
    # Master code without a name: clear error, never "request a new call".
    r = c.post("/api/settings/verify",json={"code":test_code,"owner_phone_number":phone})
    assert r.status_code==400 and "name" in r.json()["detail"].lower()
    assert "new verification call" not in r.json()["detail"]
    # Name supplied in form: verifies with no pending call, no dial.
    r = c.post("/api/settings/verify",json={"code":test_code,"owner_name":"Alice","owner_phone_number":phone})
    assert r.status_code==200, r.text
    assert v.profile("alice")=={"owner_name":"Alice","owner_phone_number":phone}
    assert not records

def test_master_code_bypasses_failed_confirm_guard_no_call_limit(account,monkeypatch):
    # Failed confirms exhausted and many prior calls: no demo/call
    # limit blocks a normal OTP or the master code.
    c, records = account
    test_code = "master-test-code"
    salt = b"test-salt-123456"
    digest = hashlib.pbkdf2_hmac("sha256", test_code.encode(), salt, 1000)
    monkeypatch.setattr(v.config, "MASTER_VERIFICATION_HASH",
        "pbkdf2_sha256$1000$" + base64.b64encode(salt).decode() + "$" + base64.b64encode(digest).decode())
    dials = []
    async def dial(call, name):
        dials.append(call)
        return {"attempt_id":"mock"}
    monkeypatch.setattr(v.sarvam, "place_sarvam_call", dial)
    now = time.monotonic()
    v.failed_confirms["alice"] = [now] * 10
    # No demo/call limit: normal voice OTP still starts (mocked).
    for _ in range(10):
        assert start(c).status_code == 200
    assert len(dials) == 10
    # Master code bypasses failed-confirm guard, no extra dial.
    body = {"code":test_code,"owner_name":"Alice","owner_phone_number":phone}
    r = c.post("/api/settings/verify",json=body)
    assert r.status_code == 200, r.text
    assert v.profile("alice") == {"owner_name":"Alice","owner_phone_number":phone}
    assert not records and len(dials) == 10

def test_no_verification_request_limit_at_all(account, monkeypatch):
    # No cooldown/hourly/global/per-account/per-phone request limit:
    # repeated requests for the same account + number, and a stranger
    # on the same number, never get 429 (Sarvam mocked).
    c, records = account
    for _ in range(10):
        assert start(c).status_code == 200
    stranger = TestClient(app, headers={"Authorization": "Bearer " + make_jwt("stranger")})
    for _ in range(5):
        r = stranger.post("/api/settings", json={"owner_name": "Stranger", "owner_phone_number": phone})
        assert r.status_code == 200, r.text
    assert "stranger" in v.pending

def test_tunnel_cors_preflight(account):
    # Local stranger-test tunnels: ngrok, Cloudflare quick tunnel, and
    # the stable named Cloudflare Tunnel hostname ghanti-dev.pi4labs.xyz.
    c, records = account
    for origin in ("https://abc-123.ngrok-free.app", "https://abc123.ngrok.io",
                   "https://abc-123.trycloudflare.com",
                   "https://ghanti-dev.pi4labs.xyz"):
        r = c.options("/api/settings", headers={
            "Origin": origin,
            "Access-Control-Request-Method": "POST",
        })
        assert r.status_code == 200, (origin, r.text)
        assert r.headers.get("access-control-allow-origin") == origin
    r = c.options("/api/settings", headers={
        "Origin": "https://evil.example.com",
        "Access-Control-Request-Method": "POST",
    })
    assert r.headers.get("access-control-allow-origin") != "https://evil.example.com"

def test_verification_503_reason_config_and_provider(account, monkeypatch):
    c, records = account
    # Local backend, Sarvam env missing + PUBLIC_BASE_URL localhost
    # (ngrok stranger case): 503 names what to set, no dial, no save.
    for name in ("SARVAM_API_KEY","SARVAM_ORG_ID","SARVAM_WORKSPACE_ID",
                 "SARVAM_APP_ID","SARVAM_CONNECTION_ID","AGENT_PHONE_NUMBER"):
        monkeypatch.setattr(v.config, name, "")
    monkeypatch.setattr(v.config, "PUBLIC_BASE_URL", "http://localhost:8000")
    dials = []
    async def dial(call, name):
        dials.append(call); return {"attempt_id":"mock"}
    monkeypatch.setattr(v.sarvam, "place_sarvam_call", dial)
    r = start(c)
    assert r.status_code == 503, r.text
    detail = r.json()["detail"]
    assert "SARVAM_API_KEY" in detail and "PUBLIC_BASE_URL" in detail
    assert "ngrok" in detail and "master code" in detail
    assert not dials and not records and not v.pending
    health = c.get("/health").json()
    assert health["dry_run"] is True and "SARVAM_API_KEY" in health["sarvam_missing"]
    # Configured with ngrok https base, provider rejects: category only.
    for name in ("SARVAM_API_KEY","SARVAM_ORG_ID","SARVAM_WORKSPACE_ID",
                 "SARVAM_APP_ID","SARVAM_CONNECTION_ID","AGENT_PHONE_NUMBER"):
        monkeypatch.setattr(v.config, name, "set")
    monkeypatch.setattr(v.config, "PUBLIC_BASE_URL", "https://abc.ngrok-free.app")
    async def reject(call, name):
        raise RuntimeError("Sarvam outbound 422: secret-ish provider body")
    monkeypatch.setattr(v.sarvam, "place_sarvam_call", reject)
    r = start(c)
    assert r.status_code == 503 and "422" in r.json()["detail"]
    assert "provider body" not in r.json()["detail"]
    assert not records and not v.pending
    # Network failure category.
    async def down(call, name):
        raise ConnectionError("boom")
    monkeypatch.setattr(v.sarvam, "place_sarvam_call", down)
    r = start(c)
    assert r.status_code == 503 and "could not reach Sarvam" in r.json()["detail"]


def test_verification_401_auth_detail(account, monkeypatch):
    c, records = account
    for name in ("SARVAM_API_KEY","SARVAM_ORG_ID","SARVAM_WORKSPACE_ID",
                 "SARVAM_APP_ID","SARVAM_CONNECTION_ID","AGENT_PHONE_NUMBER"):
        monkeypatch.setattr(v.config, name, "set")
    monkeypatch.setattr(v.config, "PUBLIC_BASE_URL", "https://abc.ngrok-free.app")
    async def reject(call, name):
        raise RuntimeError("Sarvam outbound 401: secret-ish provider body")
    monkeypatch.setattr(v.sarvam, "place_sarvam_call", reject)
    r = start(c)
    assert r.status_code == 503, r.text
    detail = r.json()["detail"]
    assert "401 auth" in detail and "sk_samvaad_" in detail
    assert "SARVAM_ORG_ID" in detail and "SARVAM_CONNECTION_ID" in detail
    assert "provider body" not in detail
    assert not records and not v.pending
    health = c.get("/health").json()
    assert health["sarvam_key_is_voice_agents"] is False
    monkeypatch.setattr(v.config, "SARVAM_API_KEY", "sk_samvaad_mock")
    assert c.get("/health").json()["sarvam_key_is_voice_agents"] is True

def test_duplicate_verify_idempotent_and_master_hash_code(account, monkeypatch):
    # Reported live case: verify 200, duplicate submit 400 overwrote
    # success. Duplicate with same number must stay success.
    c, records = account
    assert start(c).status_code == 200
    code = v.pending["alice"]["code"]
    body = {"code": code, "owner_name": "Alice", "owner_phone_number": phone}
    r = c.post("/api/settings/verify", json=body)
    assert r.status_code == 200, r.text
    assert r.json()["verified"] is True
    assert r.json()["owner_phone_masked"] == "***3210"
    settings = c.get("/api/settings").json()
    assert settings["owner_phone_set"] is True
    assert settings["owner_phone_masked"] == "***3210"
    assert v.profile("alice")["owner_phone_number"] == phone
    # Exact duplicate click: still 200, already-verified message.
    r = c.post("/api/settings/verify", json=body)
    assert r.status_code == 200, r.text
    assert "already verified" in r.json()["message"]
    # Wrong number is not idempotent success.
    r = c.post("/api/settings/verify",
               json={**body, "owner_phone_number": "+919000000009"})
    assert r.status_code == 400
    # Master code containing '#' and longer than 6 chars (the old
    # maxlength=6 field truncated it): verifies, duplicate too.
    test_code = "#master-code-123"
    salt = b"test-salt-123456"
    digest = hashlib.pbkdf2_hmac("sha256", test_code.encode(), salt, 1000)
    monkeypatch.setattr(v.config, "MASTER_VERIFICATION_HASH",
        "pbkdf2_sha256$1000$" + base64.b64encode(salt).decode() + "$" + base64.b64encode(digest).decode())
    mbody = {"code": test_code, "owner_name": "Alice",
             "owner_phone_number": "+919000000002"}
    r = c.post("/api/settings/verify", json=mbody)
    assert r.status_code == 200, r.text
    assert v.profile("alice")["owner_phone_number"] == "+919000000002"
    assert c.post("/api/settings/verify", json=mbody).status_code == 200
    settings = c.get("/api/settings").json()
    assert settings["owner_phone_set"] is True
    assert settings["owner_phone_masked"] == "***0002"

def test_dashboard_verify_ui_guard():
    # Static flow proof: code field must not truncate master codes,
    # submit must guard duplicates and clear/open on success.
    import pathlib
    ui = pathlib.Path(__file__).resolve().parents[2] / "ghanti-ui"
    html = (ui / "dashboard.html").read_text(encoding="utf-8")
    js = (ui / "dashboard.js").read_text(encoding="utf-8")
    assert 'maxlength="6"' not in html
    assert 'id="verifyBtn"' in html and 'id="callCodeBtn"' in html
    for text in (html, js):
        assert "verifyBusy" in text
        assert "Verifying..." in text
        assert "result.verified" in text
        assert "location.hash" in text and "'calls'" in text
