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
    monkeypatch.setattr(v, "pending", {})
    monkeypatch.setattr(v, "recent", [])
    monkeypatch.setattr(v, "failed_confirms", {})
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
    assert start(c).status_code == 200 and records == {"verification_calls_used":1}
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
    assert start(c).status_code==429
    code=v.pending["alice"]["code"]
    for _ in range(5):
        assert confirm(c,"bad").status_code==400
    assert confirm(c,code).status_code==400
    v.recent.clear()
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

def test_master_code_no_call_no_demo_count(account,monkeypatch):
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
    assert "verification_calls_used" not in records and not dials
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
    monkeypatch.setattr(v.db, "get_user", lambda owner: {"email":owner,"name":""})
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
    assert "verification_calls_used" not in records

def test_master_code_bypasses_all_call_limits(account,monkeypatch):
    # Every limit exhausted: verification-call rate, failed confirms,
    # and the persisted demo counter. Master code still verifies,
    # with no pending OTP and no dial.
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
    v.recent.extend([(now, "alice", phone)] * 7)
    v.failed_confirms["alice"] = [now] * 10
    records["verification_calls_used"] = 7
    # Normal voice OTP is still limited.
    assert start(c).status_code == 429
    assert not dials
    # Master code bypasses all of it and does not dial or count.
    body = {"code":test_code,"owner_name":"Alice","owner_phone_number":phone}
    r = c.post("/api/settings/verify",json=body)
    assert r.status_code == 200, r.text
    assert v.profile("alice") == {"owner_name":"Alice","owner_phone_number":phone}
    assert records["verification_calls_used"] == 7 and not dials
