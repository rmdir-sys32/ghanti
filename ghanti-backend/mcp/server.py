"""Ghanti MCP server (Python).

Gives any coding agent two tools:
  call_me(summary, question)  -> rings the owner's phone via Ghanti Core
  get_call_result(call_id)   -> spoken reply + transcript after the call

Run:  python mcp/server.py   (stdio transport, for Claude Code / Codex)
Env:  GHANTI_URL (default http://localhost:8000), GHANTI_API_KEY
"""
import os

import httpx
from mcp.server.fastmcp import FastMCP

GHANTI_URL = os.getenv("GHANTI_URL", "http://localhost:8000").rstrip("/")
HEADERS = {"X-API-Key": os.getenv("GHANTI_API_KEY", "")}

mcp = FastMCP("ghanti")


@mcp.tool()
def call_me(summary: str, question: str = "") -> dict:
    """Call the owner on their phone with a spoken summary.

    Use when you finish a task, get stuck, or need a decision and the
    owner may be away from the keyboard. Keep summary under 3 sentences.
    Returns a call_id; poll get_call_result for the spoken reply.
    """
    r = httpx.post(
        f"{GHANTI_URL}/api/calls",
        json={"summary": summary, "question": question, "source": "mcp"},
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


if __name__ == "__main__":
    mcp.run()
