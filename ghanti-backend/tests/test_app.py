import os
os.environ.setdefault("ADMIN_EMAIL", "admin@test.com,second@test.com")
from fastapi.testclient import TestClient
import app
from auth.logic import make_jwt
import db
test_owner = "verified@example.com"
test_auth = {"Authorization":"Bearer "+make_jwt(test_owner)}
c=TestClient(app.app, headers=test_auth)
def seed_verified():
    db.add_user(test_owner, "test-hash", "Tester")
    db.save_verified_phone(test_owner, "Tester", "+919999999999")
seed_verified()  # mocked verification: text test needs verified destination, no OTP call

def test_health(): assert c.get("/health").json()["ok"]
def test_signup_login():
    assert c.post("/api/signup",json={"email":"noname@b.com","password":"x"}).status_code==400
    c.post("/api/signup",json={"name":"Asha","email":"a@b.com","password":"x"})
    r=c.post("/api/login",json={"email":"a@b.com","password":"x"})
    assert r.status_code==200 and r.json()["token"].count(".")==2
    auth={"Authorization":"Bearer "+r.json()["token"]}
    assert c.get("/api/settings",headers=auth).json()["owner_name"]=="Asha"  # signup name is display name
def test_settings_and_call():
    user = {"Authorization":"Bearer "+make_jwt("unverified@example.com")}
    assert c.post("/api/calls",json={"summary":"test"},headers=user).status_code==403
    assert not c.get("/api/settings",headers=user).json()["owner_phone_set"]
    import hashlib, re
    fallback=c.get("/api/settings",headers=user).json()["owner_name"]
    assert fallback=="User-"+hashlib.sha256(b"unverified@example.com").hexdigest()[-5:]
    assert re.fullmatch(r"User-[0-9a-f]{5}", fallback)
def _token(email):
    c.post("/api/signup",json={"name":"Test User","email":email,"password":"secret123"})
    return c.post("/api/login",json={"email":email,"password":"secret123"}).json()["token"]
def test_waitlist():
    assert c.post("/api/waitlist",json={"email":"Wait@Test.com"}).json()["ok"]
    assert c.post("/api/waitlist",json={"email":"wait@test.com"}).json()["added"] is True  # duplicates kept
    assert c.post("/api/waitlist",json={"email":"nope"}).status_code==400
def test_me_link_only_for_admin():
    admin=_token("admin@test.com"); other=_token("other@test.com")
    assert "link" in c.get("/api/me",headers={"Authorization":"Bearer "+admin}).json()
    assert "link" not in c.get("/api/me",headers={"Authorization":"Bearer "+other}).json()
    assert TestClient(app.app).get("/api/me").status_code==401
def test_data_tables_hidden_from_normal_users():
    admin=_token("second@test.com"); other=_token("other@test.com")
    tables=c.get("/api/data/tables",headers={"Authorization":"Bearer "+admin}).json()
    assert {t["name"] for t in tables}>={"kv","waitlist","calls","users"}
    rows=c.get("/api/data/tables/waitlist",headers={"Authorization":"Bearer "+admin}).json()["rows"]
    assert any(r["email"]=="wait@test.com" for r in rows)
    assert c.get("/api/data/tables",headers={"Authorization":"Bearer "+other}).status_code==404
    assert TestClient(app.app).get("/api/data/tables").status_code==401
    assert c.get("/api/admin/me",headers={"Authorization":"Bearer "+admin}).status_code==404
def test_simulate_text_conversation_tool_call():
    r=c.post("/api/simulate",json={"summary":"Login done","question":"Deploy now?","conversation":"You: What is in app.py?\nYou: Yes deploy it","coding_agent_answer":"FastAPI routes"})
    d=r.json(); assert d["ok"] and d["user_response"]=="Yes deploy it"
    assert d["tool_calls"][0]["tool"]=="ask_coding_agent" and d["tool_calls"][0]["answer"]=="FastAPI routes"
    assert c.get("/api/calls/"+d["call_id"]).json()["status"]=="completed"
def test_call_always_rings_no_conditions():
    # No event, no conditions endpoint: a call request always goes through.
    assert c.get("/api/conditions").status_code==404
    d=c.post("/api/simulate",json={"summary":"Done","question":"Deploy?","conversation":"You: Yes deploy it"}).json()
    assert d["ok"] and d["user_response"]=="Yes deploy it"
def test_dashboard_hides_admin_and_has_logout():
    html=c.get("/ui/dashboard.html").text
    js=c.get("/ui/dashboard.js").text
    assert 'href="console.html"' not in html and 'id="traceNav" href="#traces" hidden' in html
    assert 'id="logout"' in html and "Logout" in html and "removeItem" in js
    assert c.get("/ui/console.html").status_code==200
def test_calls_used_counts_actual_calls_only_no_limit():
    settings=c.get("/api/settings").json()
    assert "demo_call_limit" not in settings
    before=settings["calls_used"]
    c.post("/api/sample-call")
    c.post("/api/simulate",json={"summary":"x","question":"y?","conversation":"You: yes"})
    assert c.get("/api/settings").json()["calls_used"]==before

def test_no_demo_limit_many_mocked_calls():
    # More than the old 7-call cap, Sarvam mocked: none blocked.
    from calls import logic
    seed_verified()
    dials=[]
    async def fake_place(call, owner_name):
        dials.append(call["id"])
        return {"attempt_id":f"attempt-no-limit-{len(dials)}"}
    original=logic.place_sarvam_call; logic.place_sarvam_call=fake_place
    try:
        before=c.get("/api/settings").json()["calls_used"]
        for i in range(10):
            r=c.post("/api/calls",json={"summary":f"mocked {i}","question":"ok?","source":"ui"})
            assert r.status_code==200, r.text
            d=r.json()
            assert "demo_limit_checked" not in [t["step"] for t in d["trace"]]
            # Complete it so the one-active-call guard clears.
            c.post("/webhook/sarvam",json={"attempt_id":d["attempt_id"],"status":"completed","duration":"1","final_agent_variables":{"user_response":"Yes"},"interaction_transcript":[]})
        assert len(dials)==10
        assert c.get("/api/settings").json()["calls_used"]==before+10
    finally:
        logic.place_sarvam_call=original
def test_neon_only_dev_prod_branches():
    # Neon only: health says env label + neon-postgres, no SQLite file.
    health = c.get("/health").json()
    assert health["env"] in ("dev", "prod") and health["db"] == "neon-postgres"
    assert health["build"] == "2026-12-28-chatgpt-oauth"
    import config
    assert config.DATABASE_LABEL == "neon-postgres"
    assert not hasattr(config, "DATABASE_PATH")
    # Missing DATABASE_URL = clear startup error, no fallback.
    import subprocess, sys
    env = {k: v for k, v in os.environ.items() if k != "DATABASE_URL"}
    env["DATABASE_URL"] = ""
    env["GHANTI_ENV"] = "dev"
    run = subprocess.run([sys.executable, "-c", "import config"],
                         capture_output=True, text=True, env=env,
                         cwd=str(config.ROOT))
    assert run.returncode != 0
    assert "DATABASE_URL is required" in run.stderr
    assert "Neon production branch" in run.stderr
def test_dotenv_file_is_loaded():
    # GHANTI_ENV in ghanti-backend/.env must actually take effect:
    # config._load_dotenv_file reads KEY=value lines, real env wins.
    import config
    assert hasattr(config,"_load_dotenv_file")
    example=(config.ROOT/".env.example").read_text()
    assert "GHANTI_ENV=dev" in example
def test_simulate_trace_saved_in_db_and_retrieved(monkeypatch):
    d=c.post("/api/simulate",json={"summary":"Login done","question":"Deploy now?","conversation":"You: What is in app.py?\nYou: Yes deploy it","coding_agent_answer":"FastAPI routes"}).json()
    steps=[t["step"] for t in d["trace"]]
    assert steps==["trigger_received","voice_agent","call_record","tool_call","pending_question","tool_result","user_response","done"], steps
    assert all(t["created_at"] and t["detail"] for t in d["trace"])
    import config
    monkeypatch.setattr(config, "ADMIN_EMAILS", set())
    assert "trace" not in c.get("/api/calls/"+d["call_id"]).json()
    assert all("trace" not in row for row in c.get("/api/calls").json())
    monkeypatch.setattr(config, "ADMIN_EMAILS", {test_owner})
    assert c.get("/api/settings").json()["can_view_traces"]
    saved=c.get("/api/calls/"+d["call_id"]).json()
    assert saved["trace"]==d["trace"]
    listed=[x for x in c.get("/api/calls").json() if x["id"]==d["call_id"]][0]
    assert listed["trace"]==d["trace"]
    import db
    assert db.load_trace(d["call_id"])==d["trace"]
def test_real_call_path_trace_with_mocked_sarvam(monkeypatch=None):
    # Mock Sarvam outbound: no real call, but real backend steps traced.
    import asyncio
    from calls import logic
    async def fake_place(call, owner_name):
        return {"attempt_id":"attempt-test-1"}
    seed_verified()
    original=logic.place_sarvam_call; logic.place_sarvam_call=fake_place
    try:
        before=c.get("/api/settings").json()["calls_used"]
        d=c.post("/api/calls",json={"summary":"mocked real path","question":"ok?","source":"ui"}).json()
        steps=[t["step"] for t in d["trace"]]
        assert steps==["trigger_received","call_record_saved","sarvam_outbound_request","sarvam_outbound_response","call_record_updated"], steps
        assert "attempt-test-1" in d["trace"][3]["detail"]
        assert "+919999999999" not in " ".join(t["detail"] for t in d["trace"])  # phone masked
        # Actual placed call counts (+1); sample/simulate after it do not
        assert c.get("/api/settings").json()["calls_used"]==before+1
        c.post("/api/sample-call")
        c.post("/api/simulate",json={"summary":"x","question":"y?","conversation":"You: yes"})
        assert c.get("/api/settings").json()["calls_used"]==before+1
        # Webhook trace appended to same DB trace
        c.post("/webhook/sarvam",json={"attempt_id":"attempt-test-1","status":"completed","duration":"30","final_agent_variables":{"user_response":"Yes"},"interaction_transcript":[{"role":"user","en_text":"Yes"}]})
        saved=c.get("/api/calls/"+d["id"]).json()
        assert [t["step"] for t in db.load_trace(saved["id"])][-2:]==["webhook_received","transcript_saved"]
        assert saved["user_response"]=="Yes"
    finally:
        logic.place_sarvam_call=original
def test_dashboard_shows_saved_trace():
    # Dashboard loads its script and keeps saved trace rendering.
    html=c.get("/ui/dashboard.html").text
    js=c.get("/ui/dashboard.js").text
    assert 'dashboard.js' in html and "Trace" in js and "Only visible with a Super Admin account" in html and "renderTraces" in js
def test_sample_and_simulate_report_saved_db():
    # User must see which DB file got the row (dev vs prod confusion)
    health=c.get("/health").json()
    sample=c.post("/api/sample-call").json()
    assert sample["env"]==health["env"] and sample["db"]==health["db"]
    assert c.get("/api/calls/"+sample["id"]).status_code==200
    sim=c.post("/api/simulate",json={"summary":"x","question":"y?","conversation":"You: yes"}).json()
    assert sim["env"]==health["env"] and sim["db"]==health["db"]
    assert "trace" not in c.get("/api/calls/"+sim["call_id"]).json()
    console=c.get("/ui/console.html").text
    assert "setInterval" not in console and "refreshTables" in console
def test_no_second_call_or_test_while_one_running():
    # While a call/test is running, sample/simulate/call all get 409.
    seed_verified()
    import time, db
    from calls.logic import load_calls, save_call
    active={"id":"active-test-1","owner_email":test_owner,"created_at":int(time.time()),"status":"calling","summary":"running","question":"ok?","agent_name":"coding agent","source":"ui","context":"","phone_number":"","attempt_id":"a1","user_response":"","transcript":[],"error":"","duration":""}
    save_call(active)
    try:
        for path,body in [("/api/sample-call",None),("/api/simulate",{"summary":"x","question":"y?","conversation":"You: yes"}),("/api/calls",{"summary":"x","question":"y?"})]:
            r=c.post(path,json=body) if body else c.post(path)
            assert r.status_code==409 and "already running" in r.json()["detail"], (path,r.status_code,r.text)
        # Stale stuck call (older than timeout) must not block forever
        active["created_at"]=int(time.time())-10000; save_call(active)
        assert c.post("/api/simulate",json={"summary":"x","question":"y?","conversation":"You: yes"}).status_code==200
    finally:
        active["status"]="completed"; save_call(active)
    html=c.get("/ui/dashboard.html").text; js=c.get("/ui/dashboard.js").text
    assert 'id="callBtn"' in html and 'id="simBtn"' in html and "Running..." in js and "syncRunButtons" in js

def test_no_jerry_rigs_left_in_touched_flow():
    import db
    conn=db._open_database()
    cols=db._column_names(conn, "calls")
    tables=set(db._table_names(conn))
    conn.close()
    assert "event" not in cols and "pending_questions" in tables
    assert not hasattr(db,"save_calls")
    # Per-call pending: answering one call does not answer the other
    db.set_pending_question("call-a","What in a.py?"); db.set_pending_question("call-b","What in b.py?")
    db.answer_pending_question("answer for b","call-b")
    assert db.get_pending_question("call-a")["answer"]==""
    assert db.get_pending_question("call-b")["answer"]=="answer for b"
    # No silent truncation: long summary stored in full
    long_summary="x"*1500
    d=c.post("/api/simulate",json={"summary":long_summary,"question":"y?","conversation":"You: yes"}).json()
    assert c.get("/api/calls/"+d["call_id"]).json()["summary"]==long_summary
    assert len(d["call_id"])==32  # full uuid hex, not shortened
def test_remote_mcp_tools_list():
    # Remote MCP over streamable HTTP: initialize + tools/list, no clone.
    headers={**test_auth,"Accept":"application/json, text/event-stream"}
    with TestClient(app.app) as client:
        r=client.post("/mcp/",json={"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-03-26","capabilities":{},"clientInfo":{"name":"test","version":"1"}}},headers=headers)
        assert r.status_code==200 and "ghanti" in r.text
        r=client.post("/mcp/",json={"jsonrpc":"2.0","id":2,"method":"tools/list","params":{}},headers=headers)
        assert r.status_code==200
        for tool in ("call_me","wait_for_result","answer_question"):
            assert tool in r.text
def test_root_serves_styled_landing():
    # Root / is the landing page; its CSS/logo must resolve from /, not /ui/.
    r=c.get("/")
    assert r.status_code==200 and "Enter the era" in r.text
    assert 'href="/ui/styles.css"' in r.text and 'src="/ui/logo.svg"' in r.text
    assert 'href="/ui/login.html?mode=signup"><button type="button">Sign up</button>' in r.text
    assert 'href="/ui/login.html"><button type="button">Sign in</button>' in r.text
    assert 'Join the Waitlist' not in r.text and 'type="email"' not in r.text
    assert c.get("/ui/styles.css").status_code==200
    assert c.get("/ui/logo.svg").status_code==200
    assert c.get("/ui/dashboard.html").status_code==200
    assert c.get("/ui/login.html").status_code==200
def test_delete_call_removes_call_trace_and_pending():
    # Delete option in call log: call + trace + pending all gone, 404 after.
    import db
    sample=c.post("/api/sample-call").json()
    db.set_pending_question(sample["id"],"delete me?")
    assert db.load_trace(sample["id"]) and db.get_pending_question(sample["id"])
    r=c.delete("/api/calls/"+sample["id"])
    assert r.status_code==200 and r.json()=={"ok":True,"deleted":sample["id"]}
    assert c.get("/api/calls/"+sample["id"]).status_code==404
    assert db.load_trace(sample["id"])==[] and db.get_pending_question(sample["id"]) is None
    assert sample["id"] not in [x["id"] for x in c.get("/api/calls").json()]
    assert c.delete("/api/calls/"+sample["id"]).status_code==404
    js=c.get("/ui/dashboard.js").text
    assert "Delete" in js and "confirm(" in js and "method: 'DELETE'" in js
def test_call_log_table_always_rendered_and_connect_hidden():
    html=c.get("/ui/dashboard.html").text; js=c.get("/ui/dashboard.js").text
    assert "<th>Device</th>" in js  # rendered heading
    for head in ("Call","Status","Time","Conversation"):
        assert f"<th>{head}</th>" in html  # static skeleton, never collapsed Loading bar
    assert 'id="connect" hidden' in html and "id==='connect'&&page==='calls'" not in js
    assert "No calls yet." in js and 'class="secondary delete"' in js
    assert "dashboard.js?v=" in html  # cache-bust, browsers get latest JS
    assert "https://ghanti.pi4labs.xyz/mcp" in html and "mcp/server.py" not in html
def test_sarvam_payload_and_422_detail(monkeypatch=None):
    # Mock Sarvam: payload has only defined variables + https webhook;
    # a 422 keeps Sarvam's validation detail instead of hiding it.
    import asyncio, config
    from calls import sarvam
    seen={}
    class Resp:
        status_code=422; text='{"detail":[{"loc":["webhook_config","url"],"msg":"bad url"}]}'
        def json(self): return {}
    class Client:
        def __init__(self,*a,**k): pass
        async def __aenter__(self): return self
        async def __aexit__(self,*a): pass
        async def post(self,url,json,headers): seen.update(url=url,payload=json); return Resp()
    old={k:getattr(config,k) for k in ("SARVAM_API_KEY","SARVAM_ORG_ID","SARVAM_WORKSPACE_ID","SARVAM_APP_ID","SARVAM_CONNECTION_ID","AGENT_PHONE_NUMBER","PUBLIC_BASE_URL")}
    try:
        for k in old: setattr(config,k,"x")
        config.PUBLIC_BASE_URL="https://ghanti.pi4labs.xyz"; config.AGENT_PHONE_NUMBER="+918000000000"
        sarvam.httpx.AsyncClient=Client
        call={"id":"t1","summary":"s","context":"ctx","question":"q?","agent_name":"coding agent","phone_number":"+919999999999"}
        try:
            asyncio.run(sarvam.place_sarvam_call(call,"Tabish")); assert False
        except RuntimeError as e:
            assert "422" in str(e) and "bad url" in str(e)
        vars_=seen["payload"]["app_config"]["agent_variables"]
        assert set(vars_)=={"user_name","agent_name","summary","question"} and "ctx" in vars_["summary"]
        assert seen["payload"]["webhook_config"]["url"]=="https://ghanti.pi4labs.xyz/webhook/sarvam"
        config.PUBLIC_BASE_URL="http://localhost:8000"
        assert sarvam._sarvam_is_configured() is False  # localhost webhook = 422, dry-run instead
    finally:
        for k,v in old.items(): setattr(config,k,v)


def test_neon_postgres_sql_translation():
    # Neon Postgres only; the wrapper translates shorthand SQL forms.
    import db
    t = db._PostgresConnection._translate
    assert t("SELECT * FROM calls WHERE id=?") == "SELECT * FROM calls WHERE id=%s"
    assert "BIGSERIAL PRIMARY KEY" in t(
        "CREATE TABLE waitlist (id INTEGER PRIMARY KEY AUTOINCREMENT, email TEXT)")
    assert "ON CONFLICT (id) DO UPDATE" in t(
        "INSERT OR REPLACE INTO calls (id) VALUES (?)")
    assert "ON CONFLICT (email) DO NOTHING" in t(
        "INSERT OR IGNORE INTO users VALUES (?,?,?)")
    assert "ON CONFLICT (k) DO UPDATE" in t("INSERT OR REPLACE INTO kv VALUES (?,?)")

def test_text_test_requires_verified_destination_no_call():
    # Unverified: clear 403, no record, no call placed.
    unverified = {"Authorization":"Bearer "+make_jwt("unverified-text@example.com")}
    before = c.get("/api/settings").json()["calls_used"]
    calls_before = len(c.get("/api/calls").json())
    r = c.post("/api/simulate", json={"summary":"x","question":"y?","conversation":"You: yes"}, headers=unverified)
    assert r.status_code == 403 and "Verify your phone in Settings" in r.json()["detail"]
    # Destination override is rejected even for a verified owner.
    r = c.post("/api/simulate", json={"summary":"x","question":"y?","conversation":"You: yes","phone_number":"+919000000000"})
    assert r.status_code == 403
    # No identity at all: 401, same as other authenticated routes.
    assert TestClient(app.app).post("/api/simulate", json={"summary":"x"}).status_code == 401
    assert len(c.get("/api/calls").json()) == calls_before
    # Verified (mocked OTP, seed_verified): works, actual-call count unchanged.
    d = c.post("/api/simulate", json={"summary":"x","question":"y?","conversation":"You: yes"}).json()
    assert d["ok"] and "verified destination ***9999" in d["trace"][0]["detail"]
    assert c.get("/api/settings").json()["calls_used"] == before

def test_call_log_isolated_per_user():
    # Every user sees only their own log: list, detail, delete, answer.
    import db
    from fastapi import HTTPException
    alice = {"Authorization":"Bearer "+make_jwt("alice-log@example.com")}
    bob = {"Authorization":"Bearer "+make_jwt("bob-log@example.com")}
    db.add_user("alice-log@example.com", "test-hash", "Alice")
    db.add_user("bob-log@example.com", "test-hash", "Bob")
    db.save_verified_phone("alice-log@example.com", "Alice", "+919111111111")
    db.save_verified_phone("bob-log@example.com", "Bob", "+919222222222")
    a = c.post("/api/sample-call", headers=alice).json()
    b = c.post("/api/simulate", json={"summary":"bob only","question":"ok?","conversation":"You: yes"}, headers=bob).json()
    assert a["owner_email"] == "alice-log@example.com"
    alice_ids = [x["id"] for x in c.get("/api/calls", headers=alice).json()]
    bob_ids = [x["id"] for x in c.get("/api/calls", headers=bob).json()]
    assert a["id"] in alice_ids and b["call_id"] not in alice_ids
    assert b["call_id"] in bob_ids and a["id"] not in bob_ids
    # Other user's call: detail and delete are 404, row untouched.
    assert c.get("/api/calls/"+a["id"], headers=bob).status_code == 404
    assert c.delete("/api/calls/"+a["id"], headers=bob).status_code == 404
    assert c.get("/api/calls/"+a["id"], headers=alice).status_code == 200
    # No identity at all: 401 everywhere.
    anon = TestClient(app.app)
    assert anon.get("/api/calls").status_code == 401
    assert anon.get("/api/calls/"+a["id"]).status_code == 401
    assert anon.delete("/api/calls/"+a["id"]).status_code == 401
    assert anon.post("/api/sample-call").status_code == 401
    # Answer: Bob cannot answer Alice's pending question, Alice can.
    db.set_pending_question(a["id"], "alice question?")
    assert c.post("/api/answer", json={"answer":"bob","call_id":a["id"]}, headers=bob).status_code == 404
    assert c.post("/api/answer", json={"answer":"alice","call_id":a["id"]}, headers=alice).status_code == 200
    # Remote MCP tools enforce the connected owner the same way.
    import remote_mcp
    from calls.verification import mcp_owner
    token = mcp_owner.set("bob-log@example.com")
    try:
        try:
            remote_mcp.get_call_result(a["id"]); assert False
        except HTTPException as e:
            assert e.status_code == 404
        assert remote_mcp.get_call_result(b["call_id"])["owner_email"] == "bob-log@example.com"
    finally:
        mcp_owner.reset(token)
    # Local MCP sends the personal key as Bearer identity.
    import config
    local_mcp = (config.ROOT/"mcp"/"server.py").read_text()
    assert "GHANTI_PERSONAL_KEY" in local_mcp and "Bearer " in local_mcp
    # Settings shows who is signed in; dashboard renders it read-only.
    assert c.get("/api/settings", headers=alice).json()["email"] == "alice-log@example.com"
    html = c.get("/ui/dashboard.html").text; js = c.get("/ui/dashboard.js").text
    assert 'id="signedInAs"' in html and "Signed in as " in html and "Signed in as " in js
    assert "method: 'DELETE', headers: { Authorization:" in js  # delete sends token
    # Legacy ownerless row: backfilled to first configured admin at
    # startup migration, hidden from normal users, console sees all.
    import time as _time
    legacy = {"id":"legacy-isolation-1","created_at":int(_time.time()),"status":"completed",
              "summary":"legacy","question":"","agent_name":"coding agent","source":"mcp",
              "context":"","phone_number":"","attempt_id":"","user_response":"yes",
              "transcript":[],"error":"","duration":""}
    db.save_call(legacy)
    db._migrations_done = False; db.init_database()  # simulate restart
    assert "legacy-isolation-1" not in [x["id"] for x in c.get("/api/calls", headers=alice).json()]
    admin = {"Authorization":"Bearer "+make_jwt("admin@test.com")}
    admin_ids = [x["id"] for x in c.get("/api/calls", headers=admin).json()]
    assert "legacy-isolation-1" in admin_ids and a["id"] not in admin_ids  # own log only
    rows = c.get("/api/data/tables/calls", headers=admin).json()["rows"]
    row_ids = {r["id"] for r in rows}
    assert {"legacy-isolation-1", a["id"], b["call_id"]} <= row_ids  # console sees all
    assert [r for r in rows if r["id"]=="legacy-isolation-1"][0]["owner_email"] == "admin@test.com"
    assert c.delete("/api/calls/legacy-isolation-1", headers=admin).status_code == 200
    assert c.delete("/api/calls/"+a["id"], headers=alice).status_code == 200


def test_login_signup_relative_api_no_localhost_and_cors():
    """Other people must be able to login: no localhost API base.

    Login page posts to relative /api/login|signup (same origin),
    shows Logging in... loader, and a failed fetch shows a clear error
    instead of hanging pending. CORS allows the public waitlist
    origin; signup+login work with a non-localhost Origin header.
    """
    html = c.get("/ui/login.html").text
    assert 'const API=""' in html
    assert "http://localhost" not in html and "127.0.0.1" not in html
    assert "Logging in..." in html and "Creating account..." in html and "Could not reach the server" in html
    assert "AbortController" in html  # timeout, never pending forever
    for page in ("dashboard.html", "dashboard.js", "index.html", "landing.html"):
        assert "http://localhost" not in c.get("/ui/" + page).text
    origin = {"Origin": "https://tryghanti.vercel.app"}
    pre = c.options("/api/login", headers={**origin,
                    "Access-Control-Request-Method": "POST",
                    "Access-Control-Request-Headers": "content-type"})
    assert pre.status_code == 200
    assert pre.headers.get("access-control-allow-origin") == "https://tryghanti.vercel.app"
    email = "remote-login@example.com"
    r = c.post("/api/signup", headers=origin,
               json={"name": "Remote User", "email": email, "password": "secret123"})
    assert r.status_code == 200 and r.json()["token"]
    r = c.post("/api/login", headers=origin,
               json={"email": email, "password": "secret123"})
    assert r.status_code == 200 and r.json()["token"]
    r = c.post("/api/login", headers=origin,
               json={"email": email, "password": "wrong-password"})
    assert r.status_code == 401 and r.json()["detail"]


def test_change_name_without_phone_verification():
    email = "name-edit@example.com"
    auth = {"Authorization": "Bearer " + _token(email)}
    assert c.patch("/api/settings/name", json={"name": "  New Name  "}, headers=auth).json() == {"name": "New Name"}
    settings = c.get("/api/settings", headers=auth).json()
    assert settings["owner_name"] == "New Name"
    assert not settings["owner_phone_set"]
    assert c.patch("/api/settings/name", json={"name": " "}, headers=auth).status_code == 400
    assert TestClient(app.app).patch("/api/settings/name", json={"name": "Other"}).status_code == 401


def test_connect_webhook_example_matches_request():
    import json
    from pathlib import Path
    from schemas import CallRequest

    html = (Path(__file__).resolve().parents[2] / "ghanti-ui/dashboard.html").read_text(encoding="utf-8")
    body = json.loads(html.split('<code id="webhookBody">')[1].split("</code>")[0])
    request = CallRequest(**body)
    assert set(body) == {"summary", "question", "agent_name", "context"}
    assert all(getattr(request, key) == value for key, value in body.items())
    assert request.source == "webhook" and request.phone_number == ""
    assert CallRequest(summary="Update").question == ""
    assert "copyConnectBlock('webhookBody',this)" in html
