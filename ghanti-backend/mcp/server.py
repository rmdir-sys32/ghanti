"""Ghanti MCP server: lets a coding agent ring the owner's phone.

MCP is how tools like Claude Code / Codex call outside functions. This
file exposes four tools; each one is a thin HTTP call to Ghanti Core
(the FastAPI backend), which does the real work of placing the call
through Sarvam and saving the result.

The flow for a coding agent:
1. call_me(summary, question)      -> phone rings, returns a call_id
2. wait_for_result(call_id)        -> blocks until something happens
3. If the owner asked a question mid-call, it comes back as
   pending_question: answer it with answer_question(answer, call_id), then
   wait_for_result again on the same call.
4. Final result has the owner's spoken reply (user_response) and the
   full transcript. get_call_result(call_id) reads the same record
   without waiting.

Run:  python mcp/server.py   (stdio transport, for Claude Code / Codex)
Env:  GHANTI_URL (default http://localhost:8000),
      GHANTI_PERSONAL_KEY = personal agent key (gh_...) generated
      in the dashboard API keys section. Sent as
      Authorization: Bearer <key>; the key decides whose calls
      these tools can create, read and answer. A deleted key
      fails with 401 on the next tool call.
Tool names below are the public MCP interface: do not rename them.
"""

import os
import time

import httpx
from mcp.server.fastmcp import FastMCP, Icon

GHANTI_URL = os.getenv("GHANTI_URL", "http://localhost:8000").rstrip("/")
_PERSONAL_KEY = os.getenv("GHANTI_PERSONAL_KEY", "")
# Personal agent keys (gh_...) and JWTs go as Bearer; identity on the
# backend resolves them to the owning account for every tool call.
API_KEY_HEADERS = {"Authorization": "Bearer " + _PERSONAL_KEY} if _PERSONAL_KEY else {}

# Public Ghanti logo (red Devanagari ghanti): MCP clients show it
# next to the server name. Same file is the site favicon.
GHANTI_ICON = Icon(
    src="https://ghanti.pi4labs.xyz/ui/logo.svg",
    mimeType="image/svg+xml",
    sizes=["any"],
)

mcp = FastMCP(
    "Ghanti",
    instructions="Ghanti rings the owner's phone with a spoken summary and question, then returns their spoken reply.",
    website_url="https://ghanti.pi4labs.xyz",
    icons=[GHANTI_ICON],
)


def _result(response):
    """Return backend JSON, or raise with its detail (403/401/409).

    raise_for_status alone hides why Ghanti refused (unverified
    phone, revoked key, call already running); the coding agent
    needs that sentence to tell the owner what to fix.
    """
    if response.status_code >= 400:
        try:
            detail = response.json().get("detail") or response.text
        except Exception:
            detail = response.text
        raise RuntimeError(f"Ghanti {response.status_code}: {detail}")
    return response.json()


@mcp.tool()
def call_me(summary: str, question: str = "", context: str = "", client_name: str = "") -> dict:
    """Call the owner on their phone with a spoken summary.

    Use only when the owner explicitly asked you to call them, e.g.
    "call me after you are done". The call always rings. Keep summary under 3 sentences.
    Put relevant file snippets, diffs, or errors in context so common
    follow-ups answer instantly. Anything else comes back live as
    pending_question for you to handle.
    Returns a call_id. Then loop wait_for_result(call_id) until the call
    ends: if it returns pending_question, the owner asked something
    mid-call: read files / check whatever is needed, answer fast with
    answer_question, then wait_for_result again. Final result has the
    owner's spoken reply (user_response) and full transcript.
    Supply client_name with your client name, such as Codex or Claude Code.
    """
    response = httpx.post(
        f"{GHANTI_URL}/api/calls",
        json={
            "summary": summary,
            "question": question,
            "context": context,
            "source": "mcp",
            "agent_name": client_name.strip()[:120] or "Unknown client",
        },
        headers=API_KEY_HEADERS,
        timeout=30,
    )
    return _result(response)


@mcp.tool()
def get_call_result(call_id: str) -> dict:
    """Get the status, spoken reply, and transcript of a Ghanti call."""
    response = httpx.get(
        f"{GHANTI_URL}/api/calls/{call_id}", headers=API_KEY_HEADERS, timeout=30
    )
    return _result(response)


@mcp.tool()
def wait_for_result(call_id: str, timeout_seconds: int = 20) -> dict:
    """Wait for the next thing on the call: owner's mid-call question or call end.

    Blocks up to timeout_seconds (max 25), checking every second, so the
    coding agent does not burn turns polling. Returns early with
    pending_question, or with final status + user_response + transcript.
    If it returns waiting=true, call it again.
    """
    # Cap the wait so one tool call never blocks the agent for long.
    deadline = time.time() + max(1, min(timeout_seconds, 25))
    result = {}
    while True:
        result = get_call_result(call_id)
        if result.get("pending_question"):
            return result
        if result.get("status") in ("completed", "failed", "dry_run") or result.get("user_response"):
            return result
        if time.time() >= deadline:
            return {**result, "waiting": True}
        time.sleep(1)


@mcp.tool()
def answer_question(answer: str, call_id: str = "") -> dict:
    """Answer the owner's live mid-call question.

    Use when get_call_result shows pending_question. Keep answer short
    and spoken-friendly; the voice agent reads it on the same call.
    """
    response = httpx.post(
        f"{GHANTI_URL}/api/answer",
        json={"answer": answer, "call_id": call_id},
        headers=API_KEY_HEADERS,
        timeout=30,
    )
    return _result(response)


if __name__ == "__main__":
    mcp.run()
