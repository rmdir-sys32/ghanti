"""ChatGPT OAuth: discovery, DCR, PKCE consent, token, MCP access."""
import base64
import hashlib
import secrets
from urllib.parse import parse_qs, urlparse

from fastapi.testclient import TestClient

import app
import config
import db
from calls import verification as v

c = TestClient(app.app)
REDIRECT = "https://chatgpt.com/connector/oauth/test-callback"


def _pkce():
    verifier = secrets.token_urlsafe(48)
    challenge = base64.urlsafe_b64encode(
        hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    return verifier, challenge


def _register(auth_method="none"):
    r = c.post("/oauth/register", json={
        "client_name": "ChatGPT",
        "redirect_uris": [REDIRECT],
        "grant_types": ["authorization_code", "refresh_token"],
        "response_types": ["code"],
        "scope": "ghanti.call offline_access",
        "token_endpoint_auth_method": auth_method,
    })
    assert r.status_code == 201, r.text
    return r.json()


def _authorize(client_id, email="oauth@example.com", password="secret123"):
    verifier, challenge = _pkce()
    params = {
        "client_id": client_id, "redirect_uri": REDIRECT,
        "response_type": "code", "scope": "ghanti.call offline_access",
        "state": "state-1", "code_challenge": challenge,
        "code_challenge_method": "S256",
        "resource": config.PUBLIC_BASE_URL.rstrip("/") + "/mcp",
    }
    page = c.get("/oauth/authorize", params=params)
    assert page.status_code == 200 and "ghanti.call" in page.text
    r = c.post("/oauth/authorize", data={
        **params, "email": email, "password": password,
        "decision": "allow"}, follow_redirects=False)
    assert r.status_code == 302, r.text
    query = parse_qs(urlparse(r.headers["location"]).query)
    assert query["state"] == ["state-1"]
    assert query["iss"] == [config.PUBLIC_BASE_URL.rstrip("/")]
    return query["code"][0], verifier


def test_discovery_metadata_and_mcp_challenge():
    resource = c.get("/.well-known/oauth-protected-resource")
    assert resource.status_code == 200
    assert resource.json()["scopes_supported"] == ["ghanti.call"]
    assert resource.json()["resource"].endswith("/mcp")
    assert c.get("/.well-known/oauth-protected-resource/mcp").status_code == 200
    meta = c.get("/.well-known/oauth-authorization-server").json()
    assert meta["registration_endpoint"].endswith("/oauth/register")
    assert meta["code_challenge_methods_supported"] == ["S256"]
    assert "none" in meta["token_endpoint_auth_methods_supported"]
    assert meta["authorization_response_iss_parameter_supported"] is True
    challenge = c.post("/mcp/", json={})
    assert challenge.status_code == 401
    assert "resource_metadata=" in challenge.headers["www-authenticate"]
    assert 'scope="ghanti.call"' in challenge.headers["www-authenticate"]


def test_dcr_rejects_bad_redirect_and_scope():
    bad = c.post("/oauth/register", json={
        "redirect_uris": ["http://evil.example/callback"]})
    assert bad.status_code == 400
    bad_scope = c.post("/oauth/register", json={
        "redirect_uris": [REDIRECT], "scope": "admin"})
    assert bad_scope.status_code == 400


def test_full_oauth_flow_pkce_token_refresh_and_mcp_identity():
    c.post("/api/signup", json={
        "name": "OAuth User", "email": "oauth@example.com",
        "password": "secret123"})
    db.save_verified_phone("oauth@example.com", "OAuth User", "+919222222222")
    client = _register()
    code, verifier = _authorize(client["client_id"])
    token = c.post("/oauth/token", data={
        "grant_type": "authorization_code", "code": code,
        "client_id": client["client_id"], "redirect_uri": REDIRECT,
        "code_verifier": verifier,
        "resource": config.PUBLIC_BASE_URL.rstrip("/") + "/mcp"})
    assert token.status_code == 200, token.text
    body = token.json()
    assert body["token_type"] == "Bearer" and body["expires_in"] == 3600
    assert "ghanti.call" in body["scope"]
    # OAuth token works for MCP identity, not as a general API identity.
    assert v.identity("Bearer " + body["access_token"],
                      allow_oauth=True) == "oauth@example.com"
    try:
        v.identity("Bearer " + body["access_token"])
        assert False
    except Exception as error:
        assert error.status_code == 401
    # Code is one-use.
    replay = c.post("/oauth/token", data={
        "grant_type": "authorization_code", "code": code,
        "client_id": client["client_id"], "redirect_uri": REDIRECT,
        "code_verifier": verifier})
    assert replay.status_code == 400
    # Refresh rotates: old refresh dies, new access works.
    refreshed = c.post("/oauth/token", data={
        "grant_type": "refresh_token",
        "refresh_token": body["refresh_token"],
        "client_id": client["client_id"]})
    assert refreshed.status_code == 200, refreshed.text
    assert refreshed.json()["access_token"] != body["access_token"]
    replay_refresh = c.post("/oauth/token", data={
        "grant_type": "refresh_token",
        "refresh_token": body["refresh_token"],
        "client_id": client["client_id"]})
    assert replay_refresh.status_code == 400


def test_wrong_pkce_redirect_and_password_blocked():
    c.post("/api/signup", json={
        "name": "OAuth Two", "email": "oauth2@example.com",
        "password": "secret123"})
    client = _register()
    verifier, challenge = _pkce()
    params = {
        "client_id": client["client_id"], "redirect_uri": REDIRECT,
        "response_type": "code", "scope": "ghanti.call",
        "code_challenge": challenge, "code_challenge_method": "S256"}
    wrong_redirect = c.get("/oauth/authorize", params={
        **params, "redirect_uri": REDIRECT + "-evil"})
    assert wrong_redirect.status_code == 400
    wrong_password = c.post("/oauth/authorize", data={
        **params, "email": "oauth2@example.com", "password": "wrong",
        "decision": "allow"}, follow_redirects=False)
    assert wrong_password.status_code == 200
    assert "Wrong email or password" in wrong_password.text
    code, _verifier = _authorize(
        client["client_id"], "oauth2@example.com", "secret123")
    wrong_pkce = c.post("/oauth/token", data={
        "grant_type": "authorization_code", "code": code,
        "client_id": client["client_id"], "redirect_uri": REDIRECT,
        "code_verifier": "wrong-verifier-value-that-is-long-enough"})
    assert wrong_pkce.status_code == 400


def test_confidential_client_secret_hashed_and_required():
    client = _register("client_secret_post")
    assert client["client_secret"]
    stored = db.get_oauth_client(client["client_id"])
    assert stored["client_secret_hash"] != client["client_secret"]
    code, verifier = _authorize(client["client_id"])
    missing = c.post("/oauth/token", data={
        "grant_type": "authorization_code", "code": code,
        "client_id": client["client_id"], "redirect_uri": REDIRECT,
        "code_verifier": verifier})
    assert missing.status_code == 401
