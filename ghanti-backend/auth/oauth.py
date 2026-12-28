"""Minimal OAuth 2.1 authorization server for the remote MCP server.

ChatGPT cannot send Ghanti's personal API key. It discovers OAuth from
the protected-resource metadata, dynamically registers a client, sends
the user here to sign in and consent, then exchanges a PKCE-protected
authorization code for an opaque access token. Codes and tokens are
stored only as SHA-256 hashes in Neon (db.oauth_* tables).
"""

import base64
import hashlib
import html
import secrets
import time
from urllib.parse import parse_qs, urlencode, urlparse

import config
import db
from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse

router = APIRouter()
SCOPE = "ghanti.call"
CODE_TTL_SECONDS = 300
ACCESS_TTL_SECONDS = 3600
REFRESH_TTL_SECONDS = 30 * 86400


def issuer():
    """Canonical issuer/resource base for this deployment."""
    return config.PUBLIC_BASE_URL.rstrip("/")


def resource_url():
    """Canonical MCP resource identifier ChatGPT echoes back."""
    return issuer() + "/mcp"


def _hash(value):
    """SHA-256 hash for stored codes, tokens, and client secrets."""
    return hashlib.sha256(str(value).encode()).hexdigest()


def _error(error, description, status=400):
    """OAuth JSON error, never cached."""
    return JSONResponse(
        {"error": error, "error_description": description},
        status_code=status,
        headers={"Cache-Control": "no-store", "Pragma": "no-cache"},
    )


def _valid_redirect_uri(uri):
    """HTTPS redirect, or HTTP loopback for local MCP clients only."""
    try:
        parsed = urlparse(str(uri))
    except Exception:
        return False
    if parsed.fragment or not parsed.hostname:
        return False
    if parsed.scheme == "https":
        return True
    return parsed.scheme == "http" and parsed.hostname in (
        "localhost", "127.0.0.1", "::1")


def _requested_scope(value):
    """Only ghanti.call (plus offline_access for refresh) is granted."""
    requested = set(str(value or SCOPE).split())
    if not requested <= {SCOPE, "offline_access"}:
        return None
    return " ".join(sorted(requested | {SCOPE}))


def _resource_ok(value):
    """Accept the canonical MCP resource, with/without trailing slash."""
    if not value:
        return True
    return str(value).rstrip("/") in (issuer(), resource_url())


@router.get("/.well-known/oauth-protected-resource")
@router.get("/.well-known/oauth-protected-resource/mcp")
def protected_resource_metadata():
    """RFC 9728 metadata: where ChatGPT finds the authorization server."""
    return {
        "resource": resource_url(),
        "authorization_servers": [issuer()],
        "scopes_supported": [SCOPE],
        "bearer_methods_supported": ["header"],
        "resource_name": "Ghanti",
        "resource_documentation": issuer() + "/",
    }


@router.get("/.well-known/oauth-authorization-server")
@router.get("/.well-known/openid-configuration")
def authorization_server_metadata():
    """RFC 8414 metadata for dynamic registration + PKCE flow."""
    base = issuer()
    return {
        "issuer": base,
        "authorization_endpoint": base + "/oauth/authorize",
        "token_endpoint": base + "/oauth/token",
        "registration_endpoint": base + "/oauth/register",
        "response_types_supported": ["code"],
        "grant_types_supported": ["authorization_code", "refresh_token"],
        "code_challenge_methods_supported": ["S256"],
        "token_endpoint_auth_methods_supported": [
            "none", "client_secret_post", "client_secret_basic"],
        "scopes_supported": [SCOPE, "offline_access"],
        "authorization_response_iss_parameter_supported": True,
    }


@router.post("/oauth/register")
async def register_client(request: Request):
    """Dynamic client registration (RFC 7591), exact redirect URIs."""
    try:
        body = await request.json()
    except Exception:
        return _error("invalid_client_metadata", "JSON body required.")
    redirect_uris = body.get("redirect_uris") or []
    if (not isinstance(redirect_uris, list) or not redirect_uris
            or not all(_valid_redirect_uri(uri) for uri in redirect_uris)):
        return _error(
            "invalid_redirect_uri",
            "redirect_uris must be HTTPS (or HTTP loopback), no fragment.")
    grant_types = body.get("grant_types") or ["authorization_code"]
    if not set(grant_types) <= {"authorization_code", "refresh_token"}:
        return _error("invalid_client_metadata", "Unsupported grant type.")
    response_types = body.get("response_types") or ["code"]
    if response_types != ["code"]:
        return _error("invalid_client_metadata", "Only response_type code.")
    scope = _requested_scope(body.get("scope"))
    if scope is None:
        return _error("invalid_client_metadata", "Unsupported scope.")
    auth_method = body.get("token_endpoint_auth_method") or "none"
    if auth_method not in ("none", "client_secret_post", "client_secret_basic"):
        return _error("invalid_client_metadata", "Unsupported auth method.")
    client_id = "ghc_" + secrets.token_urlsafe(24)
    client_secret = ""
    if auth_method != "none":
        client_secret = secrets.token_urlsafe(32)
    client = {
        "client_id": client_id,
        "client_secret_hash": _hash(client_secret) if client_secret else "",
        "client_name": str(body.get("client_name") or "MCP client")[:120],
        "redirect_uris": redirect_uris,
        "grant_types": grant_types,
        "response_types": response_types,
        "scope": scope,
        "token_endpoint_auth_method": auth_method,
    }
    db.create_oauth_client(client)
    response = {
        "client_id": client_id,
        "client_id_issued_at": int(time.time()),
        "client_name": client["client_name"],
        "redirect_uris": redirect_uris,
        "grant_types": grant_types,
        "response_types": response_types,
        "scope": scope,
        "token_endpoint_auth_method": auth_method,
    }
    if client_secret:
        response["client_secret"] = client_secret
        response["client_secret_expires_at"] = 0
    return JSONResponse(response, status_code=201,
                        headers={"Cache-Control": "no-store"})


def _validate_authorize(params):
    """Return (client, scope, error_response) for an authorize request."""
    client = db.get_oauth_client(params.get("client_id", ""))
    if not client:
        return None, "", _error("invalid_client", "Unknown client_id.", 400)
    redirect_uri = params.get("redirect_uri", "")
    if redirect_uri not in client["redirect_uris"]:
        return None, "", _error(
            "invalid_request", "redirect_uri is not registered exactly.", 400)
    scope = _requested_scope(params.get("scope"))
    problem = ""
    if params.get("response_type") != "code":
        problem = ("unsupported_response_type", "Only response_type=code.")
    elif not params.get("code_challenge") or params.get(
            "code_challenge_method") != "S256":
        problem = ("invalid_request", "PKCE S256 code_challenge is required.")
    elif scope is None:
        problem = ("invalid_scope", "Only ghanti.call is supported.")
    elif not _resource_ok(params.get("resource")):
        problem = ("invalid_target", "resource must be the Ghanti MCP URL.")
    if problem:
        query = {"error": problem[0], "error_description": problem[1],
                 "iss": issuer()}
        if params.get("state"):
            query["state"] = params["state"]
        separator = "&" if "?" in redirect_uri else "?"
        return client, "", RedirectResponse(
            redirect_uri + separator + urlencode(query), status_code=302)
    return client, scope, None


def _consent_page(params, client, error=""):
    """Ghanti login + consent form; password never leaves this origin."""
    hidden = "".join(
        f'<input type="hidden" name="{html.escape(key)}" '
        f'value="{html.escape(str(value), quote=True)}">'
        for key, value in params.items() if value)
    error_html = (f'<p class="error">{html.escape(error)}</p>' if error else "")
    return HTMLResponse(f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Connect Ghanti</title><link rel="icon" href="/favicon.svg">
<style>
body{{font-family:system-ui,sans-serif;background:#fafafa;color:#171717;
display:grid;place-items:center;min-height:100vh;margin:0;padding:20px}}
main{{background:white;border:1px solid #e5e5e5;border-radius:18px;
padding:28px;max-width:420px;width:100%;box-sizing:border-box}}
h1{{font-size:28px;margin:0 0 8px}} p{{line-height:1.5;color:#444}}
label{{display:block;font-weight:600;margin:16px 0 6px}}
input{{width:100%;box-sizing:border-box;padding:12px;border:1px solid #ccc;
border-radius:10px;font-size:16px}} button{{width:100%;padding:13px;
border:0;border-radius:999px;font-weight:700;font-size:16px;cursor:pointer}}
.allow{{background:#dd0426;color:white;margin-top:20px}}
.deny{{background:#f0f0f0;color:#222;margin-top:10px}}
.error{{color:#b00020}} .scope{{background:#fff1f3;padding:12px;
border-radius:12px;color:#333}}
</style></head><body><main>
<h1><span style="color:#dd0426">घ</span> Ghanti</h1>
<p><strong>{html.escape(client['client_name'])}</strong> wants to connect
to your Ghanti account.</p>
<p class="scope">Permission: <strong>ghanti.call</strong> — place calls to
your verified phone and read their replies.</p>
{error_html}
<form method="post" action="/oauth/authorize">{hidden}
<label>Email<input name="email" type="email" required autocomplete="email"></label>
<label>Password<input name="password" type="password" required
autocomplete="current-password"></label>
<button class="allow" name="decision" value="allow" type="submit">
Sign in and allow</button>
<button class="deny" name="decision" value="deny" type="submit" formnovalidate>
Deny</button>
</form></main></body></html>""",
        headers={"Cache-Control": "no-store"})


@router.get("/oauth/authorize")
def authorize_page(request: Request):
    """Show login/consent after validating client, redirect, PKCE."""
    params = dict(request.query_params)
    client, _scope, problem = _validate_authorize(params)
    if problem:
        return problem
    return _consent_page(params, client)


@router.post("/oauth/authorize")
async def authorize_submit(request: Request):
    """Verify Ghanti login + consent, issue one short-lived code."""
    raw = (await request.body()).decode("utf-8", "replace")
    form = {key: values[0] for key, values in parse_qs(raw).items()}
    params = {key: form.get(key, "") for key in (
        "client_id", "redirect_uri", "response_type", "scope", "state",
        "code_challenge", "code_challenge_method", "resource")}
    client, scope, problem = _validate_authorize(params)
    if problem:
        return problem
    redirect_uri = params["redirect_uri"]
    separator = "&" if "?" in redirect_uri else "?"
    if form.get("decision") != "allow":
        query = {"error": "access_denied", "iss": issuer()}
        if params.get("state"):
            query["state"] = params["state"]
        return RedirectResponse(
            redirect_uri + separator + urlencode(query), status_code=302)
    email = form.get("email", "").strip().lower()
    user = db.get_user(email)
    password_hash = hashlib.sha256(form.get("password", "").encode()).hexdigest()
    if not user or not secrets.compare_digest(user["hash"], password_hash):
        return _consent_page(params, client, "Wrong email or password.")
    code = "ghcode_" + secrets.token_urlsafe(32)
    db.create_oauth_code({
        "code_hash": _hash(code),
        "client_id": client["client_id"],
        "user_email": email,
        "redirect_uri": redirect_uri,
        "scope": scope,
        "resource": resource_url(),
        "code_challenge": params["code_challenge"],
        "expires_at": int(time.time()) + CODE_TTL_SECONDS,
    })
    query = {"code": code, "iss": issuer()}
    if params.get("state"):
        query["state"] = params["state"]
    return RedirectResponse(
        redirect_uri + separator + urlencode(query), status_code=302)


def _client_from_token_request(request, form):
    """Authenticate DCR client: none, secret in body, or HTTP Basic."""
    client_id = form.get("client_id", "")
    client_secret = form.get("client_secret", "")
    authorization = request.headers.get("authorization", "")
    if authorization.lower().startswith("basic "):
        try:
            decoded = base64.b64decode(authorization[6:]).decode()
            client_id, client_secret = decoded.split(":", 1)
        except Exception:
            return None
    client = db.get_oauth_client(client_id)
    if not client:
        return None
    method = client["token_endpoint_auth_method"]
    if method == "none":
        return client
    if not client_secret or not secrets.compare_digest(
            client["client_secret_hash"], _hash(client_secret)):
        return None
    return client


def _issue_tokens(client, email, scope):
    """Issue opaque access + refresh tokens; store hashes only."""
    access_token = "gho_" + secrets.token_urlsafe(32)
    refresh_token = "ghr_" + secrets.token_urlsafe(32)
    now = int(time.time())
    db.create_oauth_token({
        "token_hash": _hash(access_token), "kind": "access",
        "client_id": client["client_id"], "user_email": email,
        "scope": scope, "resource": resource_url(),
        "expires_at": now + ACCESS_TTL_SECONDS,
    })
    db.create_oauth_token({
        "token_hash": _hash(refresh_token), "kind": "refresh",
        "client_id": client["client_id"], "user_email": email,
        "scope": scope, "resource": resource_url(),
        "expires_at": now + REFRESH_TTL_SECONDS,
    })
    return JSONResponse({
        "access_token": access_token,
        "token_type": "Bearer",
        "expires_in": ACCESS_TTL_SECONDS,
        "refresh_token": refresh_token,
        "scope": scope,
    }, headers={"Cache-Control": "no-store", "Pragma": "no-cache"})


@router.post("/oauth/token")
async def token(request: Request):
    """Exchange code + PKCE verifier, or rotate a refresh token."""
    raw = (await request.body()).decode("utf-8", "replace")
    form = {key: values[0] for key, values in parse_qs(raw).items()}
    client = _client_from_token_request(request, form)
    if not client:
        return _error("invalid_client", "Client authentication failed.", 401)
    if not _resource_ok(form.get("resource")):
        return _error("invalid_target", "resource must be the Ghanti MCP URL.")
    grant_type = form.get("grant_type")
    if grant_type == "authorization_code":
        code = db.consume_oauth_code(_hash(form.get("code", "")))
        verifier = form.get("code_verifier", "")
        challenge = base64.urlsafe_b64encode(
            hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
        if (not code or code["client_id"] != client["client_id"]
                or code["redirect_uri"] != form.get("redirect_uri")
                or code["expires_at"] < int(time.time())
                or not secrets.compare_digest(challenge, code["code_challenge"])):
            return _error("invalid_grant", "Code, redirect, or PKCE check failed.")
        return _issue_tokens(client, code["user_email"], code["scope"])
    if grant_type == "refresh_token":
        old = db.consume_oauth_token(_hash(form.get("refresh_token", "")), "refresh")
        if (not old or old["client_id"] != client["client_id"]
                or old["expires_at"] < int(time.time())):
            return _error("invalid_grant", "Refresh token is invalid or expired.")
        return _issue_tokens(client, old["user_email"], old["scope"])
    return _error("unsupported_grant_type", "Use authorization_code or refresh_token.")


def authenticate_access_token(token):
    """Return owner email for a live ghanti.call access token, or None."""
    if not str(token).startswith("gho_"):
        return None
    row = db.get_oauth_token(_hash(token), "access")
    if (not row or row["expires_at"] < int(time.time())
            or SCOPE not in row["scope"].split()
            or row["resource"].rstrip("/") != resource_url()):
        return None
    return row["user_email"]
