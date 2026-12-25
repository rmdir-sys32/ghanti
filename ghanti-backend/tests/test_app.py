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
