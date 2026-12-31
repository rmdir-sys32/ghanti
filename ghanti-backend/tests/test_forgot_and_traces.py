"""Forgot password + temporary all-account Traces (own calls only)."""
import hashlib
import re
import time
import uuid

import config
import db
from auth import reset as reset_service
from fastapi.testclient import TestClient
from app import app

client = TestClient(app)


def _signup(label):
    email = f"{label}-{uuid.uuid4().hex[:8]}@example.com"
    response = client.post("/api/signup", json={
        "name": label.title(), "email": email, "password": "secret123"})
    assert response.status_code == 200, response.text
    return email, {"Authorization": "Bearer " + response.json()["token"]}


def _capture(monkeypatch):
    sent = {}
    monkeypatch.setattr(reset_service, "_send_reset_email",
                        lambda email, link: sent.update(email=email, link=link) or True)
    return sent


def test_forgot_generic_reset_single_use_and_revokes_session(monkeypatch):
    email, auth = _signup("forgot")
    sent = _capture(monkeypatch)
    existing = client.post("/api/forgot-password", json={"email": email})
    missing = client.post("/api/forgot-password", json={"email": "ghost@example.com"})
    assert existing.status_code == missing.status_code == 200
    assert existing.json() == missing.json()
    assert "token=" not in existing.text
    token = re.search(r"token=([\w\-]+)", sent["link"]).group(1)
    assert all(r["token_hash"] == "(hidden)"
               for r in db.table_rows("password_reset_tokens"))
    assert client.post("/api/reset-password", json={
        "token": token, "password": "newsecret456"}).status_code == 200
    assert client.post("/api/reset-password", json={
        "token": token, "password": "another789"}).status_code == 400
    assert client.get("/api/settings", headers=auth).status_code == 401
    assert client.post("/api/login", json={
        "email": email, "password": "secret123"}).status_code == 401
    login = client.post("/api/login", json={
        "email": email, "password": "newsecret456"})
    assert login.status_code == 200
    new_auth = {"Authorization": "Bearer " + login.json()["token"]}
    assert client.get("/api/settings", headers=new_auth).status_code == 200


def test_reset_expired_short_and_no_smtp(monkeypatch):
    email, _auth = _signup("expired")
    token = "expired-token-value"
    db.create_password_reset_token(
        email, hashlib.sha256(token.encode()).hexdigest(), int(time.time()) - 10)
    assert client.post("/api/reset-password", json={
        "token": token, "password": "newsecret456"}).status_code == 400
    sent = _capture(monkeypatch)
    client.post("/api/forgot-password", json={"email": email})
    fresh = re.search(r"token=([\w\-]+)", sent["link"]).group(1)
    assert client.post("/api/reset-password", json={
        "token": fresh, "password": "short"}).status_code == 400
    assert client.post("/api/reset-password", json={
        "token": fresh, "password": "longenough1"}).status_code == 200
    monkeypatch.setattr(config, "SMTP_HOST", "")
    monkeypatch.setattr(config, "PASSWORD_RESET_DEV_LOG", False)
    response = client.post("/api/forgot-password", json={"email": email})
    assert response.status_code == 200
    assert "reset link" in response.json()["message"]
    assert "token=" not in response.text


def test_traces_all_accounts_own_calls_only():
    _email_a, auth_a = _signup("tracea")
    _email_b, auth_b = _signup("traceb")
    assert client.get("/api/settings", headers=auth_a).json()["can_view_traces"] is True
    sample = client.post("/api/sample-call", headers=auth_a)
    assert sample.status_code == 200, sample.text
    call_id = sample.json()["id"]
    own = client.get("/api/calls", headers=auth_a).json()
    assert own and own[0]["trace"]
    detail = client.get(f"/api/calls/{call_id}", headers=auth_a)
    assert detail.status_code == 200 and detail.json()["trace"]
    # Isolation: the other account sees no calls and cannot fetch it.
    assert client.get("/api/calls", headers=auth_b).json() == []
    assert client.get(f"/api/calls/{call_id}", headers=auth_b).status_code == 404
    assert client.get("/api/calls").status_code == 401


def test_login_forgot_validation_and_trace_warning_pages():
    login = client.get("/ui/login.html").text
    assert "Forgot password?" in login and "/api/forgot-password" in login
    assert "Enter your email." in login and "Enter your password." in login
    assert "verified Indian (+91) mobile numbers only" in login
    reset_page = client.get("/ui/reset-password.html")
    assert reset_page.status_code == 200
    assert "/api/reset-password" in reset_page.text
    # Regression: id="confirm" collides with window.confirm, so bare
    # confirm.value is undefined and matching passwords never match.
    assert 'id="confirm"' not in reset_page.text
    assert 'id="confirmPassword"' in reset_page.text
    assert "getElementById('confirmPassword')" in reset_page.text
    assert "confirm.value" not in reset_page.text
    dashboard = client.get("/ui/dashboard.html").text
    assert "Temporary: Traces are open to all accounts for now" in dashboard
    assert "will be removed afterwards" in dashboard
    assert "Only visible with a Super Admin account" not in dashboard
