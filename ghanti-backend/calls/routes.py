"""Controller: routes for calls and settings.

Routes only receive the HTTP request and hand it to logic.py.
All decisions (is the API key right? what did Sarvam
say?) live in calls/logic.py, not here.
Text-test and mid-call ask/answer routes are at the bottom of this file,
handled by calls/ask.py.
"""

from fastapi import APIRouter, Header, Request
from schemas import CallRequest, SettingsRequest

from calls import ask as ask_service
from calls import logic as call_service

router = APIRouter()


@router.post("/webhook/trigger")
@router.post("/api/calls")
async def create_call(call_request: CallRequest, x_api_key: str = Header(default="")):
    """Start a call to the owner.

    Two URLs, same handler: /webhook/trigger for any external system,
    /api/calls for the MCP tools and dashboard.
    """
    return await call_service.trigger_call(call_request, x_api_key)


@router.post("/webhook/sarvam")
async def receive_sarvam_result(request: Request):
    """Receive the result of a finished call from Sarvam.

    Sarvam posts the transcript and the owner's spoken reply here after
    the phone call ends; logic.py saves them on the call record.
    """
    return call_service.sarvam_result(await request.json())


@router.get("/api/calls")
def list_calls():
    """Return the call history, newest first."""
    return call_service.load_calls()


@router.get("/api/calls/{call_id}")
def get_call(call_id: str):
    """Return one call: status, owner's spoken reply, and transcript.

    The MCP wait_for_result tool polls this while a call is running.
    """
    return call_service.get_call(call_id)


@router.delete("/api/calls/{call_id}")
def delete_call(call_id: str, x_api_key: str = Header(default="")):
    """Delete one call log entry, with its trace and pending question."""
    return call_service.delete_call(call_id, x_api_key)


@router.get("/api/settings")
def get_settings():
    """Return owner settings (name and phone number) for the dashboard."""
    return call_service.settings_view()


@router.post("/api/settings")
def set_settings(settings_request: SettingsRequest):
    """Save owner settings from the dashboard."""
    return call_service.set_settings(settings_request)


@router.post("/api/sample-call")
def sample_call():
    """Create a sample call record so the dashboard has something to show."""
    return call_service.sample_call()


# --- Text test + mid-call ask/answer (logic in calls/ask.py) ---


@router.post("/api/simulate")
async def run_text_simulation(request_body: dict):
    """Run one text-test message through the same flow as a real call."""
    return await ask_service.simulate(request_body)


@router.post("/api/ask")
async def ask_coding_agent(request: Request, x_api_key: str = Header(default="")):
    """Receive the owner's mid-call question from the Sarvam voice agent."""
    return await ask_service.ask_coding_agent(await request.json(), x_api_key)


@router.post("/api/answer")
def answer_question(request_body: dict, x_api_key: str = Header(default="")):
    """Receive the coding agent's answer, to be spoken on the live call."""
    return ask_service.answer_question(request_body, x_api_key)
