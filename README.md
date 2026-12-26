# Ghanti

**Anything can ring you.**

Ghanti is a voice-calling layer for anything that needs a human. Connect a system, and when it needs you, Ghanti places a real phone call with a spoken summary. You reply by voice, and your answer goes straight back to the system. No app, no screen, no dashboard to babysit.

Notifications get ignored. Alarms get snoozed. A ringing phone does not.

## What can connect

- **Coding agents** — your agent finishes, gets stuck, or needs a decision while you are away from the keyboard. Ghanti calls, you approve by voice, the agent continues. Connect over MCP with the `call_me` tool.
- **Fitness bands and health devices** — heart rate or oxygen crosses a threshold, Ghanti calls you or a family member immediately, not a silent push notification.
- **Embedded systems** — a farm soil sensor finds dry soil, a machine faults, a device needs attention. It sends one webhook, the responsible human gets a call in their language.
- **Calendars, CRMs, and dashboards** — a hot lead, a stuck customer conversation, a payment failure, a meeting you cannot miss. Any system that can send a webhook can ask Ghanti to call.

## How it works

1. Connect via **MCP** (coding agents) or a **webhook URL** (everything else).
2. Send a summary and an optional question when a human is needed.
3. Ghanti places a real phone call using Sarvam Voice Agents, speaks the summary, and asks the question.
4. Your spoken reply is captured and sent back to your system.

Guards built in: verified owner number only, call limits, and a full call log with transcripts.

## Repo layout

- `waitlist/` — landing page, live at https://tryghanti.vercel.app
- `ghanti-ui/` — dashboard: calls, conversations, settings, test, connect
- `ghanti-backend/` — FastAPI backend + Python MCP server

Built for the Sarvam AI Year-End Hackathon (Dec 25-30, 2026) with Sarvam Voice Agents, Bulbul, Saaras, and Sarvam 105B.

## Setup

Waitlist: deploy `waitlist/` on Vercel with a Vercel Blob store linked (`BLOB_READ_WRITE_TOKEN` is added automatically).

Backend:
```bash
cd ghanti-backend
pip install -r requirements.txt
cp .env.example .env   # Sarvam keys, agent number, your phone
uvicorn app:app --port 8000
```
Open http://localhost:8000 for the dashboard. Without Sarvam keys it runs in dry-run mode.

## Connect Codex (remote MCP, no clone)

Add to `~/.codex/config.toml`, restart Codex:

```toml
[mcp_servers.ghanti]
url = "https://ghanti.pi4labs.xyz/mcp"
http_headers = { "X-API-Key" = "YOUR_GHANTI_API_KEY" }
```

Tools: `call_me`, `wait_for_result`, `answer_question`. Tell your agent: "call me after you are done, stay in the wait_for_result loop, answer my mid-call questions." Local stdio fallback: `python ghanti-backend/mcp/server.py` with `GHANTI_URL` set.
