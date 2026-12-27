"""Ask logic: text-test simulation and the live mid-call question loop.

Two ways the owner can ask the coding agent something mid-call:

- Text test (simulate): the same pipeline as a real call, but Sarvam is
  replaced by a typed conversation. The coding agent loops
  wait_for_result(call_id), sees the pending question, and answers via
  answer_question -> /api/answer.
- Live call (ask_coding_agent): Sarvam's voice-agent tool posts to
  /api/ask and waits; the coding agent answers; the spoken reply goes
  back into the same call.

Each call has its own pending_questions row in the DB: the question
waits there until the coding agent's answer replaces it.
"""

import asyncio
import time
import uuid

import config
import db as store
from fastapi import HTTPException

from calls import verification
from calls.logic import check_key, ensure_no_active_call, load_calls, save_call


def _parse_conversation(raw_conversation):
    """Turn the typed test conversation into (role, text) turns.

    Accepts either a list of {"role": ..., "text": ...} dicts, or plain
    text lines like "user: ..." / "assistant: ...". A line with no role
    prefix counts as the user speaking.
    """
    turns = []
    if isinstance(raw_conversation, list):
        for turn in raw_conversation:
            if isinstance(turn, dict):
                turns.append(
                    (
                        str(turn.get("role", "user")).lower(),
                        str(turn.get("text") or turn.get("en_text") or ""),
                    )
                )

    else:
        for line in str(raw_conversation).splitlines():
            line = line.strip()
            if not line:
                continue
            lowercase_line = line.lower()
            if lowercase_line.startswith(("you:", "user:", "human:")):
                turns.append(("user", line.split(":", 1)[1].strip()))
            elif lowercase_line.startswith(("assistant:", "agent:", "ghanti:")):
                turns.append(("assistant", line.split(":", 1)[1].strip()))
            else:
                turns.append(("user", line))
    return turns


def _looks_like_question(text):
    """True if the owner's line looks like a question for the coding agent."""
    return text.strip().endswith("?") or text.lower().split(" ")[0] in (
        "what",
        "why",
        "how",
        "where",
        "which",
        "when",
        "who",
        "can",
        "is",
        "did",
    )


async def simulate(simulate_request: dict, owner: str):
    """Run a text-only test call and return a step-by-step trace.

    No phone rings and no Sarvam credit is spent. A call record is saved, and when
    the typed owner asks a question it becomes the pending question, so
    a real coding agent polling wait_for_result can answer it live. A
    plain reply (not a question) becomes the user_response instead.

    Verified-destination rule matches a real call: the owner must
    have a verified phone (tour/OTP setup complete), and a
    phone_number in the body cannot override it. Unverified owners
    get a clear 403 and no record is created. No Sarvam call is
    placed.
    """
    profile = verification.profile(owner)
    phone_number = profile.get("owner_phone_number")
    requested = str(simulate_request.get("phone_number", "")).strip()
    if not phone_number or requested and requested != phone_number:
        raise HTTPException(403, "Verify your phone in Settings first. Text test uses the same verified destination as a real call; no call was placed.")
    ensure_no_active_call(owner)
    summary = str(simulate_request.get("summary", ""))
    question = str(simulate_request.get("question", ""))
    # How long to wait for a live coding-agent answer, capped at 25s.
    wait_seconds = max(0, min(int(simulate_request.get("wait_seconds", 0)), 25))
    turns = _parse_conversation(simulate_request.get("conversation", ""))
    tool_calls = []
    transcript = []
    user_response = ""
    opening_line = f"Hi, {summary}. {question}".strip()
    transcript.append({"role": "assistant", "en_text": opening_line})

    call = {
        "id": uuid.uuid4().hex,
        "owner_email": (owner or "").strip().lower(),
        "phone_number": phone_number,
        "created_at": int(time.time()),
        "status": "simulated",
        "summary": summary,
        "question": question,
        "agent_name": "coding agent",
        "source": "simulate",
        "context": str(simulate_request.get("context", "")),
        "user_response": "",
        "transcript": transcript,
    }
    save_call(call)
    # Same trace format as shown in the text-test result, but each step
    # is saved in the DB (call_traces) as it actually runs, so it can
    # be seen later in Calls -> View. No real call is placed.
    store.add_trace(
        call["id"],
        "trigger_received",
        f"source=simulate summary={summary!r} question={question!r} "
        f"turns={len(turns)}; verified destination ***{phone_number[-4:]}; text test, no real call",
    )
    store.add_trace(call["id"], "voice_agent", opening_line)
    store.add_trace(
        call["id"],
        "call_record",
        f"call_id={call['id']} saved, coding agent loops wait_for_result('{call['id']}')",
    )

    # USER'S REQUEST
    for role, text in turns:
        if not text:
            continue
        transcript.append({"role": role, "en_text": text})
        if role != "user":
            store.add_trace(call["id"], "simulate_turn", f"{role}: {text}")
            continue
        if _looks_like_question(text):
            # Park the question where the coding agent can see it, then
            # wait for its answer (or use a pre-supplied test answer).
            pending_question = store.set_pending_question(call["id"], text)
            tool_calls.append({"tool": "ask_coding_agent", "question": text})
            store.add_trace(
                call["id"],
                "tool_call",
                f"ask_coding_agent(question={text!r}) -> pending_question set, coding agent sees it in wait_for_result",
            )
            store.add_trace(
                call["id"], "pending_question", f"question={text!r} waiting for coding agent"
            )
            answer = str(simulate_request.get("coding_agent_answer", ""))
            waited_seconds = 0.0
            while not answer and waited_seconds < wait_seconds:
                await asyncio.sleep(0.5)
                waited_seconds += 0.5
                current_pending = store.get_pending_question(call["id"]) or {}
                if current_pending.get("id") == pending_question["id"] and current_pending.get("answer"):
                    answer = current_pending["answer"]
            if not answer:
                answer = (
                    "(no coding agent answer in time, would pass question after call)"
                )
            tool_calls[-1]["answer"] = answer
            transcript.append({"role": "assistant", "en_text": answer})
            store.add_trace(
                call["id"], "tool_result", f"coding agent answered: {answer}"
            )
        else:
            user_response = text
            store.add_trace(
                call["id"],
                "user_response",
                f"captured reply for coding agent: {text}",
            )
    call["status"] = "completed"
    call["user_response"] = user_response
    call["transcript"] = transcript
    save_call(call)
    store.add_trace(
        call["id"],
        "done",
        "wait_for_result now returns user_response + transcript to coding agent",
    )
    return {
        "ok": True,
        "call_id": call["id"],
        # Read back from DB: exactly what is saved and shown later.
        "trace": store.load_trace(call["id"]),
        "tool_calls": tool_calls,
        "user_response": user_response,
        "transcript": transcript,
        "env": config.GHANTI_ENV,
        "db": config.DATABASE_LABEL,
    }


def _find_last_user_text(transcript):
    """Return the owner's most recent line from a transcript.

    Sarvam may send the transcript as a list of turns or as plain text;
    both shapes are handled. Used when Sarvam's tool call carries no
    explicit question, so the owner's last words become the question.
    """
    if isinstance(transcript, list):
        for turn in reversed(transcript):
            if isinstance(turn, dict) and str(turn.get("role", "")).lower() in (
                "user",
                "human",
            ):
                return turn.get("en_text") or turn.get("text") or ""
        return str(transcript[-1]) if transcript else ""
    lines = [
        line.strip() for line in str(transcript or "").splitlines() if line.strip()
    ]
    for line in reversed(lines):
        if line.lower().startswith(("user:", "you:", "human:")):
            return line.split(":", 1)[1].strip()
    return lines[-1] if lines else ""


async def ask_coding_agent(ask_request, x_api_key):
    """Hold the live call open while the coding agent answers a question.

    Sarvam's voice agent calls this mid-call. The question is parked as
    the pending question, then we poll for the coding agent's answer for
    up to 25 seconds (Sarvam's tool max wait is 30s). On timeout the
    owner is told the question will be passed on after the call.
    """
    check_key(x_api_key)
    question = (
        ask_request.get("question")
        or _find_last_user_text(ask_request.get("transcript"))
        or ""
    ).strip()
    # Which call is this? Explicit id if Sarvam sent one, else the
    # call currently ringing (status calling) is the live one. An
    # explicit id must be that active call: a finished or unknown
    # call never gets a pending question parked on it.
    calling_ids = [c["id"] for c in load_calls() if c.get("status") == "calling"]
    # No call_id from Sarvam + several owners calling at once: never
    # guess, that could park one owner's question on another's call.
    active_call_id = calling_ids[0] if len(calling_ids) == 1 else ""
    requested_call_id = ask_request.get("call_id") or ask_request.get("ghanti_call_id") or ""
    if requested_call_id and requested_call_id != active_call_id:
        return {
            "answer": "I could not reach the coding agent in time. I will pass your question to it after this call."
        }
    call_id = requested_call_id or active_call_id
    pending_question = store.set_pending_question(call_id, question) if call_id else None
    if call_id:
        store.add_trace(
            call_id,
            "tool_call",
            f"ask_coding_agent(question={question!r}) -> pending_question set, coding agent sees it in wait_for_result",
        )
        store.add_trace(
            call_id, "pending_question", f"question={question!r} waiting for coding agent"
        )
    for _poll_attempt in range(50):  # wait up to 25s, Sarvam tool max wait is 30s
        await asyncio.sleep(0.5)
        current_pending = (store.get_pending_question(call_id) or {}) if call_id else {}
        if pending_question and current_pending.get("id") == pending_question["id"] and current_pending.get("answer"):
            if call_id:
                store.add_trace(
                    call_id,
                    "tool_result",
                    f"coding agent answered: {current_pending['answer']}",
                )
            return {"answer": current_pending["answer"]}
    if call_id:
        store.add_trace(
            call_id, "tool_result", "no coding agent answer in time (25s timeout)"
        )
    return {
        "answer": "I could not reach the coding agent in time. I will pass your question to it after this call."
    }


def answer_question(answer_request, owner):
    """Store the coding agent's answer to its owner's pending question.

    Identity (JWT or personal agent key) required; another user's
    pending question is a 404. This unblocks ask_coding_agent
    (live call) or simulate (text test), whichever is waiting.
    """
    if not owner:
        raise HTTPException(401, "login required")
    pending_question = store.answer_pending_question(
        str(answer_request.get("answer", "")), answer_request.get("call_id", ""), owner
    )
    if not pending_question:
        raise HTTPException(404, "no pending question")
    if pending_question.get("call_id"):
        store.add_trace(
            pending_question["call_id"],
            "answer_question",
            f"coding agent answer received: {pending_question['answer']}",
        )
    return {"ok": True}
