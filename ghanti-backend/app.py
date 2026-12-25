"""Ghanti Core backend.

Webhook in -> Sarvam Voice Agents instant outbound call -> webhook result back.
Runs in dry-run mode until Sarvam env vars are set, so the full flow can be
tested without spending credits.
"""
import json
import sqlite3
import hashlib, secrets, hmac, base64, time as _time
import os
import time
import uuid
from pathlib import Path

import httpx
from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

ROOT = Path(__file__).resolve().parent
UI = ROOT.parent / "ghanti-ui"
DATA = ROOT / "data"
DATA.mkdir(exist_ok=True)
CALLS_FILE = DATA / "calls.json"
SETTINGS_FILE = DATA / "settings.json"
DEMO_CALL_LIMIT = int(os.getenv("DEMO_CALL_LIMIT", "7"))  # Day 1 credit guard

SARVAM_API_KEY = os.getenv("SARVAM_API_KEY", "")
SARVAM_ORG_ID = os.getenv("SARVAM_ORG_ID", "")
SARVAM_WORKSPACE_ID = os.getenv("SARVAM_WORKSPACE_ID", "")
SARVAM_APP_ID = os.getenv("SARVAM_APP_ID", "")
SARVAM_APP_VERSION = int(os.getenv("SARVAM_APP_VERSION", "1"))
AGENT_PHONE_NUMBER = os.getenv("AGENT_PHONE_NUMBER", "")
SARVAM_CONNECTION_ID = os.getenv("SARVAM_CONNECTION_ID", "")
OWNER_PHONE_NUMBER = os.getenv("OWNER_PHONE_NUMBER", "")
OWNER_NAME = os.getenv("OWNER_NAME", "Tabish")
PUBLIC_BASE_URL = os.getenv("PUBLIC_BASE_URL", "http://localhost:8000")
GHANTI_API_KEY = os.getenv("GHANTI_API_KEY", "")

app = FastAPI(title="Ghanti Core")


from controllers.calls import load_calls, save_calls, save_settings
from controllers import calls as _calls
def load_settings(): return _calls.load_settings({"owner_name": OWNER_NAME, "owner_phone_number": OWNER_PHONE_NUMBER})


class SettingsRequest(BaseModel):
    owner_name: str
    owner_phone_number: str


class CallRequest(BaseModel):
    summary: str
    question: str = ""
    agent_name: str = "coding agent"
    source: str = "webhook"  # webhook | mcp | ui
    phone_number: str = ""  # empty = verified owner number only


def check_key(key: str):
    if GHANTI_API_KEY and key != GHANTI_API_KEY:
        raise HTTPException(401, "bad api key")


async def place_sarvam_call(call: dict) -> dict:
    """Trigger Sarvam Voice Agents Instant Outbound API."""
    if not (SARVAM_API_KEY and SARVAM_ORG_ID and SARVAM_WORKSPACE_ID and SARVAM_APP_ID):
        return {"dry_run": True, "attempt_id": f"dry-{call['id']}"}
    url = (
        "https://apps.sarvam.ai/api/outbounds/v1/orgs/"
        f"{SARVAM_ORG_ID}/workspaces/{SARVAM_WORKSPACE_ID}/outbounds"
    )
    payload = {
        "app_config": {
            "app_id": SARVAM_APP_ID,
            "app_version": SARVAM_APP_VERSION,
            "connection_config": {
                "connection_id": SARVAM_CONNECTION_ID,
                "agent_phone_number": AGENT_PHONE_NUMBER,
            },
            "agent_variables": {
                "user_name": load_settings().get("owner_name") or OWNER_NAME,
                "agent_name": call["agent_name"],
                "summary": call["summary"],
                "question": call["question"],
            },
        },
        "user_config": {"user_phone_number": call["phone_number"]},
        "webhook_config": {
            "url": f"{PUBLIC_BASE_URL}/webhook/sarvam",
            "metadata": {"ghanti_call_id": call["id"]},
        },
    }
    async with httpx.AsyncClient(timeout=30) as client:
        r = await client.post(url, json=payload, headers={"X-API-Key": SARVAM_API_KEY})
        r.raise_for_status()
        return r.json()


@app.post("/webhook/trigger")
@app.post("/api/calls")
async def trigger(req: CallRequest, x_api_key: str = Header(default="")):
    check_key(x_api_key)
    settings = load_settings()
    phone = req.phone_number or settings.get("owner_phone_number") or OWNER_PHONE_NUMBER
    if not phone:
        raise HTTPException(400, "set owner phone number first")
    if DEMO_CALL_LIMIT and len(load_calls()) >= DEMO_CALL_LIMIT:
        raise HTTPException(429, f"demo limit reached: {DEMO_CALL_LIMIT} calls")
    call = {
        "id": uuid.uuid4().hex[:12],
        "created_at": int(time.time()),
        "status": "calling",
        "summary": req.summary[:600],
        "question": req.question[:300],
        "agent_name": req.agent_name,
        "source": req.source,
        "phone_number": phone,
        "user_response": "",
        "transcript": [],
    }
    try:
        result = await place_sarvam_call(call)
        call["attempt_id"] = result.get("attempt_id", "")
        if result.get("dry_run"):
            call["status"] = "dry_run"
    except Exception as e:
        call["status"] = "failed"
        call["error"] = str(e)
    calls = load_calls()
    calls.insert(0, call)
    save_calls(calls)
    return call


@app.post("/webhook/sarvam")
async def sarvam_result(request: Request):
    """Sarvam posts the call outcome here after the attempt ends."""
    body = await request.json()
    meta = (body.get("webhook_config") or {}).get("metadata") or {}
    call_id = meta.get("ghanti_call_id", "")
    calls = load_calls()
    for call in calls:
        if call["id"] == call_id or call.get("attempt_id") == body.get("attempt_id"):
            call["status"] = body.get("status", call["status"])
            call["duration"] = body.get("duration")
            variables = body.get("final_agent_variables") or {}
            call["user_response"] = variables.get("user_response", "")
            call["transcript"] = body.get("interaction_transcript") or []
            break
    save_calls(calls)
    return {"ok": True}


@app.get("/api/calls")
def list_calls():
    return load_calls()


@app.get("/api/calls/{call_id}")
def get_call(call_id: str):
    for call in load_calls():
        if call["id"] == call_id:
            return call
    raise HTTPException(404, "call not found")


@app.get("/api/settings")
def get_settings():
    s = load_settings()
    phone = s.get("owner_phone_number", "")
    return {"owner_name": s.get("owner_name", ""), "owner_phone_set": bool(phone),
            "owner_phone_masked": ("***" + phone[-4:]) if phone else "",
            "demo_call_limit": DEMO_CALL_LIMIT, "calls_used": len(load_calls())}


@app.post("/api/settings")
def set_settings(req: SettingsRequest):
    phone = req.owner_phone_number.strip().replace(" ", "")
    if not phone.startswith("+") or len(phone) < 11:
        raise HTTPException(400, "use E.164 format, e.g. +91XXXXXXXXXX")
    save_settings({"owner_name": req.owner_name.strip(), "owner_phone_number": phone})
    return get_settings()


@app.get("/health")
def health():
    return {"ok": True, "dry_run": not bool(SARVAM_API_KEY and SARVAM_APP_ID)}


app.mount("/ui", StaticFiles(directory=UI, html=True), name="ui")


@app.get("/demo")
def index():
    return FileResponse(UI / "index.html")

@app.get("/")
def landing():
    f = UI / "landing.html"
    return FileResponse(f) if f.exists() else {"ok": True}


JWT_SECRET=os.getenv("JWT_SECRET","ghanti-dev-secret")
def make_jwt(email):
    def b(x): return base64.urlsafe_b64encode(x).rstrip(b"=").decode()
    h=b(json.dumps({"alg":"HS256","typ":"JWT"}).encode())
    pl=b(json.dumps({"sub":email,"exp":int(_time.time())+86400}).encode())
    sig=b(hmac.new(JWT_SECRET.encode(),f"{h}.{pl}".encode(),hashlib.sha256).digest())
    return f"{h}.{pl}.{sig}"
class AuthRequest(BaseModel):
    email: str
    password: str
def _users(): return _calls.store.get("users", {})
@app.post("/api/signup")
def signup(req: AuthRequest):
    users=_users()
    if req.email in users: raise HTTPException(400,"already registered")
    token=make_jwt(req.email)
    users[req.email]={"hash":hashlib.sha256(req.password.encode()).hexdigest(),"token":token}
    _calls.store.set("users",users); return {"token":token}
@app.post("/api/login")
def login(req: AuthRequest):
    u=_users().get(req.email)
    if not u or u["hash"]!=hashlib.sha256(req.password.encode()).hexdigest(): raise HTTPException(401,"wrong email or password")
    return {"token":make_jwt(req.email)}
