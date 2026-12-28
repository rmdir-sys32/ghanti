"""Remote MCP server: coding agents connect over HTTP, no clone/install.

Codex / Claude Code point at https://ghanti.pi4labs.xyz/mcp
(streamable HTTP). Tools are the same as mcp/server.py (stdio), but
call the backend logic directly in-process instead of over HTTP.
Auth: personal agent key (or JWT) as X-API-Key / Bearer, checked in
app.py middleware, which sets mcp_owner. Every tool only touches
that owner's calls; another user's call_id is a 404.
"""

import asyncio
import time
from urllib.parse import urlparse

from calls.verification import mcp_owner
import config
from calls import ask as ask_service
from calls import logic as call_service
from mcp.server.fastmcp import FastMCP, Icon
from mcp.server.transport_security import TransportSecuritySettings
from schemas import CallRequest

def _allowed_hosts_and_origins():
    """Hosts/origins MCP may be reached on: live, local, tunnel.

    The SDK checks the Host header exactly (no subdomain wildcards),
    so a tunnel hostname only works if listed. PUBLIC_BASE_URL is
    already the public address of this backend (VM, Cloudflare
    Tunnel ghanti-dev, or the current ngrok URL), so its host is
    allowed automatically; restart the backend after changing it.
    """
    hosts = ["ghanti.pi4labs.xyz", "ghanti-dev.pi4labs.xyz",
             "localhost:*", "127.0.0.1:*", "testserver"]
    origins = ["https://ghanti.pi4labs.xyz",
               "https://ghanti-dev.pi4labs.xyz"]
    public = urlparse(config.PUBLIC_BASE_URL)
    if public.hostname and public.hostname not in hosts:
        hosts.append(public.netloc)
        origins.append(f"{public.scheme}://{public.netloc}")
    return hosts, origins


_hosts, _origins = _allowed_hosts_and_origins()

# Public Ghanti logo (red Devanagari ghanti): MCP clients show it
# next to the server name. Same file is the site favicon.
GHANTI_ICON = Icon(
    src="https://ghanti.pi4labs.xyz/ui/logo.svg",
    mimeType="image/svg+xml",
    sizes=["any"],
)

# streamable_http_path="/" because app.py mounts this app at /mcp.
mcp = FastMCP(
    "Ghanti",
    instructions="Ghanti rings the owner's phone with a spoken summary and question, then returns their spoken reply.",
    website_url="https://ghanti.pi4labs.xyz",
    icons=[GHANTI_ICON],
    streamable_http_path="/",
    stateless_http=True,
    transport_security=TransportSecuritySettings(
        allowed_hosts=_hosts,
        allowed_origins=_origins,
    ),
)


@mcp.tool()
async def call_me(summary: str, question: str = "", context: str = "", client_name: str = "") -> dict:
    """Call the owner on their phone with a spoken summary.

    Use only when the owner explicitly asked you to call them, e.g.
    "call me after you are done". The call always rings. Keep summary
    under 3 sentences. Put file snippets/diffs/errors in context.
    Supply client_name with your coding client name, such as Codex, Claude Code, or Cursor.
    This is a display label supplied by the client.
    Returns a call_id. Then loop wait_for_result(call_id) until the
    call ends: pending_question means the owner asked something
    mid-call, answer it with answer_question, then wait again.
    """
    return await call_service.trigger_call(
        CallRequest(summary=summary, question=question, context=context,
                    source="mcp", agent_name=client_name.strip()[:120] or "Unknown client"),
        mcp_owner.get(),
    )


@mcp.tool()
def get_call_result(call_id: str) -> dict:
    """Get status, spoken reply, and transcript of your Ghanti call."""
    return call_service.get_call(call_id, mcp_owner.get())


@mcp.tool()
async def wait_for_result(call_id: str, timeout_seconds: int = 20) -> dict:
    """Wait for owner's mid-call question or call end (max 25s).

    Returns early with pending_question, or final status +
    user_response + transcript. If waiting=true, call it again.
    """
    deadline = time.time() + max(1, min(timeout_seconds, 25))
    while True:
        result = call_service.get_call(call_id, mcp_owner.get())
        if result.get("pending_question"):
            return result
        if result.get("status") in ("completed", "failed", "dry_run") or result.get("user_response"):
            return result
        if time.time() >= deadline:
            return {**result, "waiting": True}
        await asyncio.sleep(1)


@mcp.tool()
def answer_question(answer: str, call_id: str = "") -> dict:
    """Answer owner's live mid-call question, spoken on same call.

    Keep answer short and spoken-friendly.
    """
    return ask_service.answer_question(
        {"answer": answer, "call_id": call_id}, mcp_owner.get()
    )
