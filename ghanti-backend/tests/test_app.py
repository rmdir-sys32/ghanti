import os
os.environ.setdefault("ADMIN_EMAIL", "admin@test.com,second@test.com")
from fastapi.testclient import TestClient
import app
c=TestClient(app.app)
def test_health(): assert c.get("/health").json()["ok"]
def test_signup_login():
    c.post("/api/signup",json={"email":"a@b.com","password":"x"})
    r=c.post("/api/login",json={"email":"a@b.com","password":"x"})
    assert r.status_code==200 and r.json()["token"].count(".")==2
def test_settings_and_call():
    assert c.post("/api/settings",json={"owner_name":"Tabish","owner_phone_number":"+919999999999"}).status_code==200
    r=c.post("/api/calls",json={"summary":"test","question":"ok?"})
    assert r.status_code in (200,429)
def _token(email):
    c.post("/api/signup",json={"email":email,"password":"secret123"})
    return c.post("/api/login",json={"email":email,"password":"secret123"}).json()["token"]
def test_waitlist():
    assert c.post("/api/waitlist",json={"email":"Wait@Test.com"}).json()["ok"]
    assert c.post("/api/waitlist",json={"email":"wait@test.com"}).json()["added"] is True  # duplicates kept
    assert c.post("/api/waitlist",json={"email":"nope"}).status_code==400
def test_me_link_only_for_admin():
    admin=_token("admin@test.com"); other=_token("other@test.com")
    assert "link" in c.get("/api/me",headers={"Authorization":"Bearer "+admin}).json()
    assert "link" not in c.get("/api/me",headers={"Authorization":"Bearer "+other}).json()
    assert c.get("/api/me").status_code==401
def test_data_tables_hidden_from_normal_users():
    admin=_token("second@test.com"); other=_token("other@test.com")
    tables=c.get("/api/data/tables",headers={"Authorization":"Bearer "+admin}).json()
    assert {t["name"] for t in tables}>={"kv","waitlist","calls","users"}
    rows=c.get("/api/data/tables/waitlist",headers={"Authorization":"Bearer "+admin}).json()["rows"]
    assert any(r["email"]=="wait@test.com" for r in rows)
    assert c.get("/api/data/tables",headers={"Authorization":"Bearer "+other}).status_code==404
    assert c.get("/api/data/tables").status_code==401
    assert c.get("/api/admin/me",headers={"Authorization":"Bearer "+admin}).status_code==404
def test_simulate_text_conversation_tool_call():
    r=c.post("/api/simulate",json={"summary":"Login done","question":"Deploy now?","conversation":"You: What is in app.py?\nYou: Yes deploy it","coding_agent_answer":"FastAPI routes"})
    d=r.json(); assert d["ok"] and d["user_response"]=="Yes deploy it"
    assert d["tool_calls"][0]["tool"]=="ask_coding_agent" and d["tool_calls"][0]["answer"]=="FastAPI routes"
    assert c.get("/api/calls/"+d["call_id"]).json()["status"]=="completed"
def test_emergency_always_calls():
    c.post("/api/conditions",json={"trigger":"finished","quiet_hours":"00:00-23:59","cooldown_minutes":60})
    d=c.post("/api/simulate",json={"summary":"Heart rate high","question":"Call family?","event":"emergency","conversation":"You: Yes call them"}).json()
    assert d["ok"] and d["user_response"]=="Yes call them"
    c.post("/api/conditions",json={"trigger":"any","quiet_hours":"","cooldown_minutes":0})
def test_dashboard_hides_admin_and_has_logout():
    html=c.get("/ui/dashboard.html").text
    assert "admin" not in html.lower() and "console" not in html.lower()
    assert 'id="logout">Logout' in html and "removeItem" in html
    assert c.get("/ui/console.html").status_code==200
