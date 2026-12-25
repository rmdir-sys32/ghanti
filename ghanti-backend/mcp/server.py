"""Ghanti MCP server (Python).

Gives any coding agent two tools:
  call_me(summary, question)  -> rings the owner's phone via Ghanti Core
  get_call_result(call_id)   -> spoken reply + transcript after the call

Run:  python mcp/server.py   (stdio transport, for Claude Code / Codex)
Env:  GHANTI_URL (default http://localhost:8000), GHANTI_API_KEY
"""
import os
import time

import httpx
from mcp.server.fastmcp import FastMCP

GHANTI_URL = os.getenv("GHANTI_URL", "http://localhost:8000").rstrip("/")
HEADERS = {"X-API-Key": os.getenv("GHANTI_API_KEY", "")}

mcp = FastMCP("ghanti")


@mcp.tool()
def call_me(summary: str, question: str = "", context: str = "", event: str = "finished") -> dict:
    """Call the owner on their phone with a spoken summary.

    Use when you finish a task, get stuck, or need a decision and the
    owner may be away from the keyboard. Keep summary under 3 sentences.
    Put relevant file snippets, diffs, or errors in context so common
    follow-ups answer instantly. Anything else comes back live as
    pending_question for you to handle.
    Returns a call_id. Then loop wait_for_result(call_id) until the call
    ends: if it returns pending_question, the owner asked something
    mid-call: read files / check whatever is needed, answer fast with
    answer_question, then wait_for_result again. Final result has the
    owner's spoken reply (user_response) and full transcript.
    """
    r = httpx.post(
        f"{GHANTI_URL}/api/calls",
        json={"summary": summary, "question": question, "context": context[:2000],
              "event": event, "source": "mcp", "agent_name": "coding agent"},
        headers=HEADERS,
        timeout=30,
    )
    r.raise_for_status()
    return r.json()


@mcp.tool()
def get_call_result(call_id: str) -> dict:
    """Get the status, spoken reply, and transcript of a Ghanti call."""
    r = httpx.get(f"{GHANTI_URL}/api/calls/{call_id}", headers=HEADERS, timeout=30)
    r.raise_for_status()
    return r.json()


@mcp.tool()
def wait_for_result(call_id: str, timeout_seconds: int = 20) -> dict:
    """Wait for the next call event: owner's mid-call question or call end.

    Blocks up to timeout_seconds (max 25), checking every second, so the
    coding agent does not burn turns polling. Returns early with
    pending_question, or with final status + user_response + transcript.
    If it returns waiting=true, call it again.
    """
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
def answer_question(answer: str) -> dict:
    """Answer the owner's live mid-call question.

    Use when get_call_result shows pending_question. Keep answer short
    and spoken-friendly; the voice agent reads it on the same call.
    """
    r = httpx.post(f"{GHANTI_URL}/api/answer", json={"answer": answer},
                   headers=HEADERS, timeout=30)
    r.raise_for_status()
    return r.json()


if __name__ == "__main__":
    mcp.run()
