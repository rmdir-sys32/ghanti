"""MCP latest check: personal API key, owner isolation, verified phone.

Remote MCP (/mcp, streamable HTTP) and local stdio MCP must both:
accept the personal agent key, ring only the key owner's verified
users.phone_number, never another user's call, no event, no demo
limit. Sarvam is mocked; no real call is placed.
"""
import asyncio
import importlib.util
import os

from fastapi import HTTPException
from fastapi.testclient import TestClient

import app
import config
import db
import remote_mcp
from auth.logic import make_jwt
from calls import logic as call_service
from calls import verification as v

c = TestClient(app.app)
ACCEPT = {"Accept": "application/json, text/event-stream"}


def _user(email, phone=""):
    """Signup; optionally phone-verified via users columns (no call)."""
    c.post("/api/signup",
           json={"name": "MCP User", "email": email, "password": "secret123"})
    if phone:
        db.save_verified_phone(email, "MCP User", phone)
    return {"Authorization": "Bearer " + make_jwt(email)}


def _key(auth):
    r = c.post("/api/api-keys", json={"label": "MCP test"}, headers=auth)
    assert r.status_code == 200, r.text
    return r.json()


_live = None


def _mcp_post(headers, payload=None, host=None):
    """One streamable-HTTP MCP request through the real middleware.

    One lifespan for the whole file: the MCP session manager can
    only run once per process (same as the real backend).
    """
    global _live
    if _live is None:
        _live = TestClient(app.app)
        _live.__enter__()
    payload = payload or {
        "jsonrpc": "2.0", "id": 1, "method": "initialize",
        "params": {"protocolVersion": "2025-03-26", "capabilities": {},
                   "clientInfo": {"name": "test", "version": "1"}}}
    if host:
        headers = {**headers, "Host": host}
    return _live.post("/mcp/", json=payload,
                      headers={**ACCEPT, **headers})


def test_remote_mcp_header_variants_and_revoked_key():
    auth = _user("mcp-headers@example.com", "+919333333333")
    made = _key(auth)
    key = made["key"]
    # Bearer (Codex bearer_token_env_var), lowercase bearer, X-API-Key,
    # and raw key in Authorization all resolve to the same owner.
    for headers in ({"Authorization": "Bearer " + key},
                    {"Authorization": "bearer " + key},
                    {"Authorization": key},
                    {"X-API-Key": key}):
        r = _mcp_post(headers)
        assert r.status_code == 200, (headers.keys(), r.text)
        assert v.identity(list(headers.values())[0]) == "mcp-headers@example.com"
    # No key / wrong key: 401 before any tool runs.
    assert _mcp_post({}).status_code == 401
    assert _mcp_post({"Authorization": "Bearer gh_wrong"}).status_code == 401
    # Revoked/deleted key: 401 on the very next MCP request.
    assert c.delete("/api/api-keys/" + made["id"], headers=auth).status_code == 200
    assert _mcp_post({"Authorization": "Bearer " + key}).status_code == 401
    assert _mcp_post({"X-API-Key": key}).status_code == 401


def test_mcp_initialize_name_icon_and_favicon():
    auth = _user("mcp-icon@example.com", "+919333333334")
    key = _key(auth)["key"]
    r = _mcp_post({"Authorization": "Bearer " + key})
    assert r.status_code == 200, r.text
    assert '"name":"Ghanti"' in r.text.replace(" ", "")
    # serverInfo icons: public Ghanti logo, clients show it by the name.
    assert "https://ghanti.pi4labs.xyz/ui/logo.svg" in r.text
    assert "image/svg+xml" in r.text
    assert remote_mcp.mcp.icons[0].src.endswith("/ui/logo.svg")
    # Favicon routes serve the same logo, no auth.
    for path in ("/favicon.svg", "/favicon.ico", "/ui/logo.svg"):
        fav = c.get(path)
        assert fav.status_code == 200, path
        assert "image/svg+xml" in fav.headers["content-type"]


def test_remote_mcp_tools_list_all_four_no_event():
    auth = _user("mcp-tools@example.com", "+919444444444")
    key = _key(auth)["key"]
    headers = {"Authorization": "Bearer " + key}
    assert _mcp_post(headers).status_code == 200
    r = _mcp_post(headers, {"jsonrpc": "2.0", "id": 2,
                            "method": "tools/list", "params": {}})
    assert r.status_code == 200, r.text
    for tool in ("call_me", "wait_for_result", "answer_question",
                 "get_call_result"):
        assert tool in r.text
    # call_me takes summary/question/context only: no event field.
    assert '"event"' not in r.text


def test_mcp_call_me_verified_destination_and_isolation(monkeypatch=None):
    alice = _user("mcp-alice@example.com", "+919555555555")
    bob = _user("mcp-bob@example.com", "+919666666666")
    alice_key = _key(alice)["key"]
    _key(bob)
    # Mock Sarvam: record destination, place no real call.
    placed = []

    async def fake_place(call, owner_name):
        placed.append((call["phone_number"], owner_name))
        return {"attempt_id": "mock-attempt", "dry_run": False}

    call_service.place_sarvam_call = fake_place
    try:
        # Valid key owner: call rings only her verified column number.
        token = v.mcp_owner.set(v.identity("Bearer " + alice_key))
        try:
            result = asyncio.run(remote_mcp.call_me(
                "Build done", "Deploy now?", "diff context", client_name="Codex"))
        finally:
            v.mcp_owner.reset(token)
        assert placed == [("+919555555555", "MCP User")]
        assert result["agent_name"] == "Codex"
        assert result["source"] == "mcp"
        assert result["owner_email"] == "mcp-alice@example.com"
        assert result["phone_number"] == "+919555555555"
        assert "event" not in result
        call_id = result["id"]
        # Wrong owner: get/wait/answer are 404, never Alice's call.
        token = v.mcp_owner.set("mcp-bob@example.com")
        try:
            for fn in (lambda: remote_mcp.get_call_result(call_id),
                       lambda: asyncio.run(
                           remote_mcp.wait_for_result(call_id, 1)),
                       lambda: remote_mcp.answer_question("bob", call_id)):
                try:
                    fn()
                    assert False, "other owner's call must be 404"
                except HTTPException as e:
                    assert e.status_code == 404
        finally:
            v.mcp_owner.reset(token)
        # Owner reads it back; finish it so it stops being active.
        token = v.mcp_owner.set("mcp-alice@example.com")
        try:
            assert remote_mcp.get_call_result(call_id)["id"] == call_id
        finally:
            v.mcp_owner.reset(token)
        done = call_service.get_call(call_id, "mcp-alice@example.com")
        done["status"] = "completed"
        call_service.save_call(done)
    finally:
        import calls.sarvam as sarvam_module
        call_service.place_sarvam_call = sarvam_module.place_sarvam_call


def test_mcp_unverified_blocked_no_call():
    # Key generation already needs verification; a JWT owner without a
    # verified phone (key revoked-phone scenario) is blocked at call.
    _user("mcp-unverified@example.com")
    placed = []

    async def fake_place(call, owner_name):
        placed.append(call)
        return {"attempt_id": "x", "dry_run": False}

    call_service.place_sarvam_call = fake_place
    try:
        token = v.mcp_owner.set("mcp-unverified@example.com")
        try:
            asyncio.run(remote_mcp.call_me("hi", "ok?"))
            assert False, "unverified must be blocked"
        except HTTPException as e:
            assert e.status_code == 403 and "Verify your phone" in e.detail
        finally:
            v.mcp_owner.reset(token)
        assert placed == []
    finally:
        import calls.sarvam as sarvam_module
        call_service.place_sarvam_call = sarvam_module.place_sarvam_call


def test_active_call_guard_is_per_owner():
    # Alice's running call blocks Alice, never Bob (isolation).
    import time
    for email, phone in (("mcp-guard-a@example.com", "+919777777777"),
                         ("mcp-guard-b@example.com", "+919888888888")):
        _user(email, phone)
    db.save_call({"id": "mcp-guard-call", "owner_email": "mcp-guard-a@example.com",
                  "created_at": int(time.time()), "status": "calling",
                  "summary": "s", "question": "", "agent_name": "coding agent",
                  "source": "mcp", "context": "", "phone_number": "+919777777777",
                  "attempt_id": "mock", "user_response": "", "transcript": [],
                  "error": "", "duration": ""})
    try:
        call_service.ensure_no_active_call("mcp-guard-a@example.com")
        assert False
    except HTTPException as e:
        assert e.status_code == 409
    call_service.ensure_no_active_call("mcp-guard-b@example.com")  # no raise
    done = call_service.get_call("mcp-guard-call", "mcp-guard-a@example.com")
    done["status"] = "completed"
    call_service.save_call(done)


def test_remote_mcp_tunnel_hosts_allowed():
    # Live + Cloudflare dev tunnel always; PUBLIC_BASE_URL host (the
    # current ngrok/tunnel URL) is added at startup.
    hosts, origins = remote_mcp._allowed_hosts_and_origins()
    assert "ghanti.pi4labs.xyz" in hosts
    assert "ghanti-dev.pi4labs.xyz" in hosts
    assert "https://ghanti-dev.pi4labs.xyz" in origins
    old = config.PUBLIC_BASE_URL
    try:
        config.PUBLIC_BASE_URL = "https://abc-123.ngrok-free.app"
        hosts, origins = remote_mcp._allowed_hosts_and_origins()
        assert "abc-123.ngrok-free.app" in hosts
        assert "https://abc-123.ngrok-free.app" in origins
    finally:
        config.PUBLIC_BASE_URL = old
    # A request arriving on the dev tunnel Host passes transport checks.
    auth = _user("mcp-tunnel@example.com", "+919111111111")
    key = _key(auth)["key"]
    r = _mcp_post({"Authorization": "Bearer " + key},
                  host="ghanti-dev.pi4labs.xyz")
    assert r.status_code == 200, r.text


def test_local_stdio_mcp_sends_personal_key_and_detail():
    # Load mcp/server.py fresh with a personal key in env.
    os.environ["GHANTI_PERSONAL_KEY"] = "gh_localtestkey"
    os.environ["GHANTI_URL"] = "http://localhost:8000"
    try:
        spec = importlib.util.spec_from_file_location(
            "ghanti_local_mcp", config.ROOT / "mcp" / "server.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    finally:
        os.environ.pop("GHANTI_PERSONAL_KEY", None)
        os.environ.pop("GHANTI_URL", None)
    assert module.API_KEY_HEADERS == {"Authorization": "Bearer gh_localtestkey"}
    assert module.mcp.name == "Ghanti"
    assert module.mcp.icons[0].src == "https://ghanti.pi4labs.xyz/ui/logo.svg"
    # Backend refusal detail reaches the coding agent, not a bare 403.
    class Resp:
        status_code = 403
        text = "forbidden"

        def json(self):
            return {"detail": "Verify your phone in Settings first."}

    try:
        module._result(Resp())
        assert False
    except RuntimeError as e:
        assert "403" in str(e) and "Verify your phone" in str(e)
    # No event/demo-limit wording in either MCP server.
    for path in (config.ROOT / "remote_mcp.py",
                 config.ROOT / "mcp" / "server.py"):
        text = path.read_text()
        assert "DEMO_CALL_LIMIT" not in text and "demo_limit" not in text
    # Connect copy names the exact headers.
    html = (config.UI / "dashboard.html").read_text()
    assert "bearer_token_env_var" in html and "GHANTI_PERSONAL_KEY" in html
    assert "Authorization: Bearer" in html and "X-API-Key" in html
