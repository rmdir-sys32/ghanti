"""Ghanti Core backend.

Webhook in -> Sarvam Voice Agents instant outbound call -> webhook result back.
Runs in dry-run mode until Sarvam env vars are set, so the full flow can be
tested without spending credits.
"""
import asyncio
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
    event: str = "finished"  # finished | stuck | in doubt | emergency
    context: str = ""  # file snippet/diff/error, voice agent answers from this


class ConditionsRequest(BaseModel):
    trigger: str = "finished"  # finished | stuck | in doubt | emergency | any
    quiet_hours: str = ""  # "23:00-07:00" IST, empty = off
    cooldown_minutes: int = 0


DEFAULT_CONDITIONS = {"trigger": "finished", "quiet_hours": "", "cooldown_minutes": 0}
def load_conditions():
    return {**DEFAULT_CONDITIONS, **_calls.store.get("conditions", {})}

def _minutes(hhmm):
    h, m = hhmm.strip().split(":"); return int(h) * 60 + int(m)

def check_conditions(event: str):
    if event == "emergency": return  # health tracker etc: always call, no decision
    cond = load_conditions()
    if cond["trigger"] not in ("any", event):
        raise HTTPException(409, f"condition not met: call only when {cond['trigger']}")
    if event != "emergency" and cond["quiet_hours"]:
        try:
            start, end = (_minutes(x) for x in cond["quiet_hours"].split("-"))
            now = (int(time.time()) // 60 + 330) % 1440  # IST minutes
            quiet = start <= now < end if start <= end else now >= start or now < end
        except Exception:
            quiet = False
        if quiet:
            raise HTTPException(409, f"quiet hours: {cond['quiet_hours']} IST")
    cooldown = int(cond["cooldown_minutes"] or 0)
    last = next((c for c in load_calls() if c.get("source") != "sample"), None)
    if cooldown and last and time.time() - last.get("created_at", 0) < cooldown * 60:
        raise HTTPException(409, f"cooldown: wait {cooldown} min between calls")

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
                "summary": call["summary"] + (("\nBackground context, do not read aloud unless asked. Answer follow-up questions only from this, else say you do not know:\n" + call["context"]) if call.get("context") else ""),
                "context": call.get("context", ""),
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
    check_conditions(req.event)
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
        "event": req.event,
        "context": req.context[:2000], 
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


@app.get("/api/conditions")
def get_conditions():
    return load_conditions()


@app.post("/api/conditions")
def set_conditions(req: ConditionsRequest):
    if req.trigger not in ("finished", "stuck", "in doubt", "emergency", "any"):
        raise HTTPException(400, "bad trigger")
    if req.quiet_hours:
        try:
            start, end = req.quiet_hours.split("-"); _minutes(start); _minutes(end)
        except Exception:
            raise HTTPException(400, "quiet hours format: 23:00-07:00")
    cond = {"trigger": req.trigger, "quiet_hours": req.quiet_hours.strip(),
            "cooldown_minutes": max(0, min(req.cooldown_minutes, 1440))}
    _calls.store.set("conditions", cond)
    return cond


@app.get("/api/calls")
def list_calls():
    return load_calls()


@app.get("/api/calls/{call_id}")
def get_call(call_id: str):
    for call in load_calls():
        if call["id"] == call_id:
            pending = _calls.store.get("pending_question", {})
            if pending and not pending.get("answer") and time.time() - pending.get("created_at", 0) < 60:
                return {**call, "pending_question": pending["question"]}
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

@app.post("/api/sample-call")
def sample_call():
    calls=load_calls()
    call={"id":uuid.uuid4().hex[:8],"agent_name":"coding agent","summary":"MVP working, login and dashboard added","question":"Should I deploy now?","status":"completed","user_response":"Yes deploy it","transcript":[{"role":"assistant","en_text":"Hi Tabish, MVP working. Deploy now?"},{"role":"user","en_text":"Yes deploy it."},{"role":"assistant","en_text":"Got it."}],"source":"sample","created_at":int(time.time())}
    calls.insert(0,call); save_calls(calls); return call

# Text test mode: same pipeline as a real call, Sarvam replaced by typed
# conversation. Coding agent connects exactly like a real call: it loops
# wait_for_result(call_id), sees pending_question, answers via
# answer_question -> /api/answer, this endpoint returns that answer in trace.
# Callback URL for webhook systems comes after this works.
@app.post("/api/simulate")
async def simulate(body: dict):
    summary=str(body.get("summary",""))[:600]; question=str(body.get("question",""))[:300]
    event=str(body.get("event","finished")); wait_s=max(0,min(int(body.get("wait_seconds",0)),25))
    raw=body.get("conversation","")
    turns=[]
    if isinstance(raw,list):
        for t in raw:
            if isinstance(t,dict): turns.append((str(t.get("role","user")).lower(),str(t.get("text") or t.get("en_text") or "")))
    else:
        for line in str(raw).splitlines():
            line=line.strip()
            if not line: continue
            low=line.lower()
            if low.startswith(("you:","user:","human:")): turns.append(("user",line.split(":",1)[1].strip()))
            elif low.startswith(("assistant:","agent:","ghanti:")): turns.append(("assistant",line.split(":",1)[1].strip()))
            else: turns.append(("user",line))
    trace=[]; tool_calls=[]; transcript=[]; user_response=""
    try:
        check_conditions(event); trace.append({"step":"conditions","detail":f"event={event} allowed, call would ring"})
    except HTTPException as e:
        trace.append({"step":"conditions","detail":f"blocked: {e.detail}, no call, no credit"})
        return {"ok":False,"blocked":True,"trace":trace,"tool_calls":[],"user_response":""}
    opening=f"Hi, {summary}. {question}".strip()
    transcript.append({"role":"assistant","en_text":opening})
    trace.append({"step":"voice_agent","detail":opening})
    call={"id":uuid.uuid4().hex[:12],"created_at":int(time.time()),"status":"simulated","summary":summary,"question":question,"agent_name":"coding agent","source":"simulate","event":event,"context":str(body.get("context",""))[:2000],"user_response":"","transcript":transcript}
    calls=load_calls(); calls.insert(0,call); save_calls(calls)
    trace.append({"step":"call_record","detail":f"call_id={call['id']} saved, coding agent loops wait_for_result('{call['id']}')"})
    for role,text in turns:
        if not text: continue
        transcript.append({"role":role,"en_text":text})
        if role!="user": continue
        is_q=text.strip().endswith("?") or text.lower().split(" ")[0] in ("what","why","how","where","which","when","who","can","is","did")
        if is_q:
            pending={"id":uuid.uuid4().hex[:8],"question":text,"created_at":int(time.time()),"answer":""}
            _calls.store.set("pending_question",pending)
            tool_calls.append({"tool":"ask_coding_agent","question":text})
            trace.append({"step":"tool_call","detail":f"ask_coding_agent(question={text!r}) -> pending_question set, coding agent sees it in wait_for_result"})
            answer=str(body.get("coding_agent_answer",""))
            waited=0.0
            while not answer and waited<wait_s:
                await asyncio.sleep(0.5); waited+=0.5
                cur=_calls.store.get("pending_question",{})
                if cur.get("id")==pending["id"] and cur.get("answer"): answer=cur["answer"]
            if not answer: answer="(no coding agent answer in time, would pass question after call)"
            tool_calls[-1]["answer"]=answer
            transcript.append({"role":"assistant","en_text":answer})
            trace.append({"step":"tool_result","detail":f"coding agent answered: {answer}"})
        else:
            user_response=text
            trace.append({"step":"user_response","detail":f"captured reply for coding agent: {text}"})
    call["status"]="completed"; call["user_response"]=user_response; call["transcript"]=transcript
    calls=load_calls()
    for c in calls:
        if c["id"]==call["id"]: c.update(call)
    save_calls(calls)
    trace.append({"step":"done","detail":"wait_for_result now returns user_response + transcript to coding agent"})
    return {"ok":True,"call_id":call["id"],"trace":trace,"tool_calls":tool_calls,"user_response":user_response,"transcript":transcript}

# Live mid-call questions: Sarvam API tool -> /api/ask waits -> coding agent
# sees pending_question via get_call_result -> answers via MCP -> same call.
def _last_user_text(transcript):
    if isinstance(transcript, list):
        for turn in reversed(transcript):
            if isinstance(turn, dict) and str(turn.get("role", "")).lower() in ("user", "human"):
                return turn.get("en_text") or turn.get("text") or ""
        return str(transcript[-1]) if transcript else ""
    lines = [l.strip() for l in str(transcript or "").splitlines() if l.strip()]
    for line in reversed(lines):
        if line.lower().startswith(("user:", "you:", "human:")):
            return line.split(":", 1)[1].strip()
    return lines[-1] if lines else ""

@app.post("/api/ask")
async def ask_coding_agent(request: Request, x_api_key: str = Header(default="")):
    check_key(x_api_key)
    body = await request.json()
    question = (body.get("question") or _last_user_text(body.get("transcript")) or "").strip()
    pending = {"id": uuid.uuid4().hex[:8], "question": question,
               "created_at": int(time.time()), "answer": ""}
    _calls.store.set("pending_question", pending)
    for _ in range(50):  # wait up to 25s, Sarvam tool max wait is 30s
        await asyncio.sleep(0.5)
        current = _calls.store.get("pending_question", {})
        if current.get("id") == pending["id"] and current.get("answer"):
            return {"answer": current["answer"][:1000]}
    return {"answer": "I could not reach the coding agent in time. I will pass your question to it after this call."}

@app.post("/api/answer")
def answer_question(body: dict, x_api_key: str = Header(default="")):
    check_key(x_api_key)
    pending = _calls.store.get("pending_question", {})
    if not pending:
        raise HTTPException(404, "no pending question")
    pending["answer"] = str(body.get("answer", ""))[:1000]
    _calls.store.set("pending_question", pending)
    return {"ok": True}

# Waitlist in SQLite + super admin (only ADMIN_EMAIL, JWT checked server-side).
ADMIN_EMAILS = {e.strip().lower() for e in os.getenv("ADMIN_EMAIL", "").split(",") if e.strip()}
def _jwt_email(authorization):
    token = authorization.removeprefix("Bearer ").strip()
    try:
        h, pl, sig = token.split(".")
        def b(x): return base64.urlsafe_b64encode(x).rstrip(b"=").decode()
        expect = b(hmac.new(JWT_SECRET.encode(), f"{h}.{pl}".encode(), hashlib.sha256).digest())
        if not hmac.compare_digest(sig, expect): raise ValueError
        data = json.loads(base64.urlsafe_b64decode(pl + "=" * (-len(pl) % 4)))
        if data.get("exp", 0) < _time.time(): raise ValueError
        return str(data.get("sub", "")).lower()
    except Exception:
        raise HTTPException(401, "login required")
def require_admin(authorization):
    email = _jwt_email(authorization)
    if email not in ADMIN_EMAILS:
        raise HTTPException(404, "not found")
    return email
class WaitlistRequest(BaseModel):
    email: str
@app.post("/api/waitlist")
def join_waitlist(req: WaitlistRequest):
    email = req.email.strip().lower()
    if "@" not in email or "." not in email.split("@")[-1] or len(email) > 254:
        raise HTTPException(400, "valid email required")
    joined = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    added = _calls.store.add_waitlist(email, joined)
    return {"ok": True, "added": added}
@app.get("/api/me")
def me(authorization: str = Header(default="")):
    email = _jwt_email(authorization)
    out = {"email": email}
    if email in ADMIN_EMAILS:
        out["link"] = {"label": "Super Admin", "href": "console.html"}
    return out
@app.get("/api/data/tables")
def admin_tables(authorization: str = Header(default="")):
    require_admin(authorization)
    return _calls.store.tables()
@app.get("/api/data/tables/{name}")
def admin_table(name: str, authorization: str = Header(default="")):
    require_admin(authorization)
    rows = _calls.store.table_rows(name)
    if rows is None: raise HTTPException(404, "table not found")
    for row in rows:  # never show password hashes or tokens, even to admin
        for col in list(row):
            if col == "v" and row.get("k") == "users":
                try:
                    users = json.loads(row[col])
                    row[col] = json.dumps({e: {"registered": True} for e in users})
                except Exception:
                    row[col] = "[hidden]"
    return {"name": name, "rows": rows}
