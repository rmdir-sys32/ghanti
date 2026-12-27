"""Call logic: settings and the main call flow.

Ghanti flow: a coding agent (or another system) asks Ghanti to phone the
owner, only because the owner explicitly asked it to. There is no event
type and no condition check: a call request always rings. This file asks
Sarvam to place the call, saves the call record, and later stores
Sarvam's result when Sarvam posts it back to the webhook.
"""

import time
import uuid

import config
from calls import verification
import db as store
from fastapi import HTTPException

from calls.sarvam import place_sarvam_call

def actual_calls_used():
    """Count only real phone calls actually placed via Sarvam.

    Sample transcripts, text simulations, dry-runs and calls that failed
    before dialling have no Sarvam attempt_id, so they never count
    toward the demo limit.
    """
    return store.get("verification_calls_used", 0) + sum(
        1
        for call in load_calls()
        if call.get("attempt_id") and call.get("status") != "dry_run"
    )


# One call/test at a time: a second trigger while one is running would
# overwrite that call's pending question and confuse the coding agent.
# Stale records stop blocking after the timeout, so a stuck call (webhook
# never arrived) cannot lock Ghanti forever.
ACTIVE_CALL_TIMEOUTS = {"calling": 300, "pending": 300, "simulated": 90}


def ensure_no_active_call():
    """Raise HTTP 409 if a call or text test is already running."""
    now = time.time()
    for call in load_calls():
        timeout = ACTIVE_CALL_TIMEOUTS.get(call.get("status", ""))
        if timeout and now - (call.get("created_at") or 0) < timeout:
            # No call_id here: the running call may be another user's.
            raise HTTPException(
                409,
                "A call/test is already running. "
                "Wait for it to finish, then try again.",
            )


def load_calls(owner=None):
    """Saved calls newest first; with owner, only that user's calls."""
    return store.load_calls(owner)


def list_calls(owner):
    """One user's call log. Identity required, never the whole table."""
    if not owner:
        raise HTTPException(401, "login required")
    return store.load_calls(owner)


def save_call(call):
    """Insert or update one call record."""
    store.save_call(call)


def load_settings():
    """Return owner settings, falling back to the values from config. store is the database"""
    return store.get(
        "settings",
        {
            "owner_name": config.OWNER_NAME,
            "owner_phone_number": config.OWNER_PHONE_NUMBER,
        },
    )



def check_key(key: str):
    """Raise HTTP 401 if an API key is configured and this key is wrong."""
    if config.GHANTI_API_KEY and key != config.GHANTI_API_KEY:
        raise HTTPException(401, "bad api key")


def _masked_phone(phone_number):
    """Phone for trace detail: last 4 digits only, never the full number."""
    return "***" + phone_number[-4:] if phone_number else "(none)"


async def trigger_call(call_request, owner):
    """Place a call to the owner and save its record + real trace.

    Every step that actually runs appends a trace row in the DB as it
    happens: trigger received, demo-limit check, record saved, Sarvam
    outbound request, Sarvam response/error. Nothing else can block
    the call. Even if Sarvam fails, the record is saved as "failed".
    Only a real Sarvam call placed (attempt_id, not dry-run) counts
    toward the demo limit.
    """
    settings = verification.profile(owner)
    phone_number = settings.get("owner_phone_number")
    if not phone_number or call_request.phone_number and call_request.phone_number != phone_number:
        raise HTTPException(403, "Verify your phone in Settings first. Unverified numbers cannot receive project calls.")
    ensure_no_active_call()
    # Text fields are stored and sent in full, never silently cut.
    call = {
        "id": uuid.uuid4().hex,
        "owner_email": (owner or "").strip().lower(),
        "created_at": int(time.time()),
        "status": "calling",
        "summary": call_request.summary,
        "question": call_request.question,
        "agent_name": call_request.agent_name,
        "source": call_request.source,
        "context": call_request.context,
        "phone_number": phone_number,
        "attempt_id": "",
        "user_response": "",
        "transcript": [],
        "error": "",
        "duration": "",
    }
    store.add_trace(
        call["id"],
        "trigger_received",
        f"source={call['source']} agent={call['agent_name']} "
        f"summary={call['summary']!r} question={call['question']!r} "
        f"context_chars={len(call['context'])} phone={_masked_phone(phone_number)}",
    )
    used = actual_calls_used()
    store.add_trace(
        call["id"],
        "demo_limit_checked",
        f"actual_calls_used={used} limit={config.DEMO_CALL_LIMIT} "
        "(only real Sarvam calls count)",
    )
    if not phone_number:
        call["status"] = "failed"
        call["error"] = "set owner phone number first"
        save_call(call)
        store.add_trace(call["id"], "error", call["error"] + "; no call placed, not counted")
        raise HTTPException(400, "set owner phone number first")
    if config.DEMO_CALL_LIMIT and used >= config.DEMO_CALL_LIMIT:
        call["status"] = "failed"
        call["error"] = f"demo limit reached: {config.DEMO_CALL_LIMIT} calls"
        save_call(call)
        store.add_trace(call["id"], "error", call["error"] + "; no call placed, not counted")
        raise HTTPException(429, call["error"])
    # Save before dialling, so the record + trace exist during the call
    # and the Sarvam webhook can always find it.
    save_call(call)
    store.add_trace(
        call["id"], "call_record_saved", f"call_id={call['id']} status=calling"
    )
    store.add_trace(
        call["id"],
        "sarvam_outbound_request",
        f"agent={call['agent_name']} phone={_masked_phone(phone_number)} "
        f"summary={call['summary']!r} question={call['question']!r}",
    )
    try:
        sarvam_result_data = await place_sarvam_call(
            call, verification.display_name(owner)
        )
        call["attempt_id"] = sarvam_result_data.get("attempt_id", "")
        if sarvam_result_data.get("dry_run"):
            call["status"] = "dry_run"
        store.add_trace(
            call["id"],
            "sarvam_outbound_response",
            f"attempt_id={call['attempt_id']} dry_run={bool(sarvam_result_data.get('dry_run'))} "
            f"status={call['status']}"
            + ("; no real call placed, not counted" if call["status"] == "dry_run" else "; real call placed, counts toward demo limit"),
        )
    except Exception as error:
        call["status"] = "failed"
        call["error"] = str(error)
        store.add_trace(
            call["id"],
            "sarvam_outbound_error",
            f"{error}; failed before/at dial, not counted unless attempt_id was returned",
        )
    save_call(call)
    store.add_trace(
        call["id"],
        "call_record_updated",
        f"status={call['status']} attempt_id={call.get('attempt_id','')}",
    )
    return {**call, "trace": store.load_trace(call["id"])}


def sarvam_result(webhook_body):
    """Store the outcome Sarvam posts back after a call attempt ends.

    The call is found by the Ghanti call id we sent in the webhook
    metadata, or by Sarvam's own attempt id as a fallback. Webhook
    receipt and transcript saving are traced in the DB as they run.
    """
    webhook_metadata = (webhook_body.get("webhook_config") or {}).get("metadata") or {}
    call_id = webhook_metadata.get("ghanti_call_id", "")
    if str(call_id).startswith("otp-"):
        return {"ok": True}
    calls = load_calls()
    matched = None
    for call in calls:
        if call["id"] == call_id or (
            webhook_body.get("attempt_id")
            and call.get("attempt_id") == webhook_body.get("attempt_id")
        ):
            matched = call
            break
    trace_call_id = (matched or {}).get("id") or call_id
    if trace_call_id:
        store.add_trace(
            trace_call_id,
            "webhook_received",
            f"attempt_id={webhook_body.get('attempt_id','')} "
            f"status={webhook_body.get('status','')} matched={bool(matched)}",
        )
    if matched is not None:
        matched["status"] = webhook_body.get("status", matched["status"])
        matched["duration"] = webhook_body.get("duration")
        agent_variables = webhook_body.get("final_agent_variables") or {}
        matched["user_response"] = agent_variables.get("user_response", "")
        matched["transcript"] = webhook_body.get("interaction_transcript") or []
        save_call(matched)
        store.add_trace(
            matched["id"],
            "transcript_saved",
            f"transcript_turns={len(matched['transcript'])} "
            f"user_response={matched['user_response']!r} status={matched['status']}",
        )
    return {"ok": True}


def get_call(call_id, owner):
    """Return one of the owner's calls by id, plus fresh pending question.

    Another user's call is a 404, same as a missing one. The coding
    agent polls this while waiting. If the owner just asked a
    question mid-call (less than 60 seconds ago) and it has no answer
    yet, the question is attached so the agent can answer it live.
    """
    if not owner:
        raise HTTPException(401, "login required")
    for call in load_calls(owner):
        if call["id"] == call_id:
            pending = store.get_pending_question(call_id)
            if pending and not pending["answer"] and time.time() - pending["created_at"] < 60:
                return {**call, "pending_question": pending["question"]}
            return call
    raise HTTPException(404, "call not found")


def delete_call(call_id, owner):
    """Delete one of the owner's call log entries, trace and pending.

    Identity required; another user's call and a missing call are
    both 404, never a silent success.
    """
    if not owner:
        raise HTTPException(401, "login required")
    if not store.delete_call(call_id, owner):
        raise HTTPException(404, "call not found")
    return {"ok": True, "deleted": call_id}


def settings_view(owner):
    """Return settings for the dashboard, with the phone number masked."""
    settings = verification.profile(owner)
    phone_number = settings.get("owner_phone_number", "")
    return {
        # Who is signed in (Settings shows this read-only).
        "email": owner or "",
        # Verified name, else signup name, else User-<last5>.
        "owner_name": verification.display_name(owner),
        "owner_phone_set": bool(phone_number),
        # Only the last 4 digits are shown, never the full number.
        "owner_phone_masked": ("***" + phone_number[-4:]) if phone_number else "",
        # Lets the dashboard/user spot a stale backend process: old code
        # has no master-code path and this field is absent entirely.
        "master_verification": bool(config.MASTER_VERIFICATION_HASH),
        # Same stale-backend tell for the API keys routes: a backend
        # started before them 404s POST /api/api-keys and lacks this.
        "api_keys": True,
        "demo_call_limit": config.DEMO_CALL_LIMIT,
        "calls_used": actual_calls_used(),  # actual Sarvam calls only
        "env": config.GHANTI_ENV,
    }


def sample_call(owner):
    """Save a fake completed call in the signed-in user's own log."""
    if not owner:
        raise HTTPException(401, "login required")
    ensure_no_active_call()
    call = {
        "id": uuid.uuid4().hex,
        "owner_email": owner.strip().lower(),
        "agent_name": "coding agent",
        "summary": "MVP working, login and dashboard added",
        "question": "Should I deploy now?",
        "status": "completed",
        "user_response": "Yes deploy it",
        "transcript": [
            {"role": "assistant", "en_text": "Hi Tabish, MVP working. Deploy now?"},
            {"role": "user", "en_text": "Yes deploy it."},
            {"role": "assistant", "en_text": "Got it."},
        ],
        "source": "sample",
        "created_at": int(time.time()),
    }
    save_call(call)
    store.add_trace(
        call["id"],
        "sample_record_saved",
        "hardcoded sample transcript saved; no real call placed, not counted",
    )
    return {**call, "trace": store.load_trace(call["id"]), "env": config.GHANTI_ENV, "db": config.DATABASE_LABEL}
