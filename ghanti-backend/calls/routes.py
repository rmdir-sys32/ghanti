"""Controller: routes for calls and settings.

Routes only receive the HTTP request and hand it to logic.py.
All decisions (is the API key right? what did Sarvam
say?) live in calls/logic.py, not here.
Text-test and mid-call ask/answer routes are at the bottom of this file,
handled by calls/ask.py.
"""

from fastapi import APIRouter, Header, HTTPException, Request
import db
import config
from auth.logic import jwt_email
from calls import verification
from schemas import CallRequest, SettingsRequest

from calls import ask as ask_service
from calls import logic as call_service

router = APIRouter()


@router.post("/webhook/trigger")
@router.post("/api/calls")
async def create_call(call_request: CallRequest, x_api_key: str = Header(default=""), authorization: str = Header(default="")):
    """Start a call to the owner.

    Two URLs, same handler: /webhook/trigger for any external system,
    /api/calls for the MCP tools and dashboard.
    """
    return await call_service.trigger_call(call_request, verification.identity(authorization or x_api_key))


@router.post("/webhook/sarvam")
async def receive_sarvam_result(request: Request):
    """Receive the result of a finished call from Sarvam.

    Sarvam posts the transcript and the owner's spoken reply here after
    the phone call ends; logic.py saves them on the call record.
    """
    return call_service.sarvam_result(await request.json())


def _history_row(row, owner, authorization):
    # Traces are temporarily open to every signed-in account, but
    # only on that account's own calls: list_calls/get_call already
    # filter by owner, so another user's call (and trace) is 404.
    # Agent API keys (gh_...) do not get traces; dashboard JWT does.
    if authorization and not authorization.strip().split()[-1].startswith("gh_"):
        return row
    return {key: value for key, value in row.items() if key != "trace"}


@router.get("/api/calls")
def list_calls(authorization: str = Header(default=""), x_api_key: str = Header(default="")):
    """Return the signed-in user's own call history, newest first."""
    owner = verification.identity(authorization or x_api_key)
    return [_history_row(row, owner, authorization) for row in call_service.list_calls(owner)]


@router.get("/api/calls/{call_id}")
def get_call(call_id: str, authorization: str = Header(default=""), x_api_key: str = Header(default="")):
    """Return one of the user's calls: status, reply, transcript.

    Another user's call is 404. The MCP wait_for_result tool polls
    this (with the personal agent key) while a call is running.
    """
    owner = verification.identity(authorization or x_api_key)
    return _history_row(call_service.get_call(call_id, owner), owner, authorization)


@router.delete("/api/calls/{call_id}")
def delete_call(call_id: str, authorization: str = Header(default=""), x_api_key: str = Header(default="")):
    """Delete one of the user's call log entries, trace and pending."""
    return call_service.delete_call(call_id, verification.identity(authorization or x_api_key))


@router.get("/api/settings")
def get_settings(authorization: str = Header(default="")):
    """Return owner settings (name and phone number) for the dashboard."""
    return call_service.settings_view(jwt_email(authorization))


@router.post("/api/settings")
async def set_settings(settings_request: SettingsRequest, authorization: str = Header(default="")):
    return await verification.start(jwt_email(authorization), settings_request.owner_name, settings_request.owner_phone_number)


@router.patch("/api/settings/name")
def change_name(body: dict, authorization: str = Header(default="")):
    owner = jwt_email(authorization)
    name = str(body.get("name") or "").strip()
    if not 1 <= len(name) <= 100:
        raise HTTPException(400, "Enter a name of up to 100 characters.")
    connection = db._open_database()
    try:
        result = connection.execute("UPDATE users SET name=? WHERE lower(email)=?", (name, owner.lower()))
        connection.commit()
        if not result.rowcount:
            raise HTTPException(404, "Account not found.")
    finally:
        connection.close()
    return {"name": name}


@router.post("/api/settings/verify")
async def verify_phone(body: dict, authorization: str = Header(default="")):
    return await verification.confirm(
        jwt_email(authorization),
        str(body.get("code", "")),
        str(body.get("owner_name", "")),
        str(body.get("owner_phone_number", "")),
    )


def _require_verified(owner):
    """Agent keys only after phone verification (destination is set)."""
    if not verification.profile(owner):
        raise HTTPException(403, "Verify your phone first.")


@router.get("/api/api-keys")
def list_api_keys(authorization: str = Header(default="")):
    """List the signed-in user's API keys, masked. JWT only.

    An agent key itself cannot list keys: a leaked key must not be
    able to see or manage the account's other keys.
    """
    return {"keys": db.list_api_keys(jwt_email(authorization))}


@router.post("/api/api-keys")
@router.post("/api/settings/agent-key")
def create_api_key(body: dict = None, authorization: str = Header(default="")):
    """Generate a key: full key shown once, hash stored in api_keys."""
    owner = jwt_email(authorization)
    _require_verified(owner)
    label = str((body or {}).get("label", "Agent key"))
    return verification.create_agent_key(owner, label)


@router.delete("/api/api-keys/{key_record_id}")
def delete_api_key(key_record_id: str, authorization: str = Header(default="")):
    """Delete/revoke one of the user's keys, effective immediately.

    Sets revoked_at on the row; the next request presenting that key
    hashes it, finds no active api_keys row, and gets 401. Another
    user's key id is 404, exactly like a missing one.
    """
    owner = jwt_email(authorization)
    if not db.revoke_api_key(owner, key_record_id):
        raise HTTPException(404, "API key not found")
    return {"ok": True, "deleted": key_record_id}


@router.post("/api/sample-call")
def sample_call(authorization: str = Header(default=""), x_api_key: str = Header(default="")):
    """Create a sample call record in the signed-in user's own log."""
    return call_service.sample_call(verification.identity(authorization or x_api_key))


# --- Text test + mid-call ask/answer (logic in calls/ask.py) ---


@router.post("/api/simulate")
async def run_text_simulation(request_body: dict, x_api_key: str = Header(default=""), authorization: str = Header(default="")):
    """Run one text-test message through the same flow as a real call.

    Same identity + verified-destination rules as a real call (JWT or
    personal agent key), but no Sarvam call is placed and no demo
    call is consumed.
    """
    return await ask_service.simulate(request_body, verification.identity(authorization or x_api_key))


@router.post("/api/ask")
async def ask_coding_agent(request: Request, x_api_key: str = Header(default="")):
    """Receive the owner's mid-call question from the Sarvam voice agent."""
    return await ask_service.ask_coding_agent(await request.json(), x_api_key)


@router.post("/api/answer")
def answer_question(request_body: dict, authorization: str = Header(default=""), x_api_key: str = Header(default="")):
    """Receive the coding agent's answer, spoken on the live call.

    JWT or personal agent key identifies whose pending question
    this may answer; another user's question is 404.
    """
    return ask_service.answer_question(request_body, verification.identity(authorization or x_api_key))
