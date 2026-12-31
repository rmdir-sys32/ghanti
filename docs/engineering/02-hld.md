# High-Level Design

## System context

```mermaid
flowchart LR
    Agent[Coding agent<br/>Claude Code / Codex / Cursor / ChatGPT]
    Device[Webhook system / device]
    User[Owner in dashboard]
    Ghanti[Ghanti backend<br/>FastAPI]
    DB[(Neon Postgres)]
    Sarvam[Sarvam Voice Agents<br/>Bulbul + Saaras + 1.05B]
    Phone[Owner phone]
    Wait[Waitlist site<br/>tryghanti.vercel.app]

    Agent -->|MCP /mcp| Ghanti
    Device -->|POST /webhook/trigger| Ghanti
    User -->|HTTPS /ui + /api| Ghanti
    Ghanti --> DB
    Ghanti -->|outbound call request| Sarvam
    Sarvam -->|rings, speaks, listens| Phone
    Sarvam -->|POST /webhook/sarvam result| Ghanti
    Sarvam -->|mid-call tool POST /api/ask| Ghanti
    Wait -->|POST /api/waitlist| Ghanti
```

## Components

| Component | Where | Job |
| --- | --- | --- |
| Backend core | `ghanti-backend/` FastAPI | Auth, calls, traces, MCP, OAuth, serving UI |
| Dashboard/landing | `ghanti-ui/` plain HTML/CSS/JS | Signup, settings, call log, Connect, API keys |
| Waitlist site | `waitlist/` on Vercel | Public waitlist page only; main site stays live with signup |
| Database | Neon Postgres | All state: users, calls, traces, keys, OAuth, waitlist |
| Voice provider | Sarvam Voice Agents | Dials, speaks (Bulbul), transcribes (Saaras), converses (1.05B) |
| Remote MCP | `remote_mcp.py` at `/mcp` | `call_me`, `wait_for_result`, `answer_question`, `get_call_result` |
| Local MCP | `mcp/server.py` stdio | Same tools for local-only clients |

One backend process serves API, MCP, and static UI. That is
deliberate: smallest deployable unit, one origin, relative URLs in
the dashboard, no separate frontend build.

## Deployment topology

```mermaid
flowchart TB
    subgraph Prod
        VM[Oracle VM<br/>systemd service, HTTPS]
        Neon[(Neon Postgres<br/>one branch today)]
        Vercel[Vercel<br/>tryghanti.vercel.app]
    end
    subgraph Dev
        PC[Developer PC<br/>localhost:8000]
        Tunnel[Cloudflare Tunnel<br/>ghanti-dev subdomain]
    end
    VM --> Neon
    PC --> Neon
    Tunnel --> PC
    Vercel -.->|waitlist API| VM
```

- Main site + dashboard + MCP: `https://ghanti.pi4labs.xyz` (VM).
- Waitlist only: `https://tryghanti.vercel.app` (Vercel, root
  `waitlist/`). It intentionally does not offer signup.
- Local dev can be exposed through a stable tunnel subdomain so
  Sarvam webhooks reach a laptop. See
  [../tunnel-local-test.md](../tunnel-local-test.md).
- Today local and prod share one Neon branch. That is a known
  tradeoff, not a pattern to copy: see
  [design decisions](09-design-decisions.md).

## Key invariants

1. A call request always rings. There is no event type, quiet-hours,
   or condition gate; permission is the owner's instruction to their
   agent/device. Only verified destination + identity can block.
2. Calls go only to the owner's verified Indian (+91) mobile.
   Destination override is rejected.
3. Every record is owner-scoped. One user never sees another's calls,
   keys, or traces.
4. Traces are real: each step appends a DB row as it happens.
   No fake/demo trace data.
5. Revoking an API key takes effect on the very next request.
   Keys are hashed in DB and checked per request, no cache.
