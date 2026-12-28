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

Guards built in: verified owner number only and a full call log with transcripts.

## Repo layout

- `waitlist/` — landing page, live at https://tryghanti.vercel.app
- `ghanti-ui/` — dashboard: calls, conversations, settings, test, connect
- `ghanti-backend/` — FastAPI backend + Python MCP server

Built for the Sarvam AI Year-End Hackathon (Dec 25-30, 2026) with Sarvam Voice Agents, Bulbul, Saaras, and Sarvam's 1.05B conversation model.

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

## Connect your coding agent (remote MCP, no clone)

Works with ChatGPT, Claude Code, Claude Desktop, Codex, Cursor, and any MCP client that supports remote
(streamable HTTP) servers. Generate a personal key in the dashboard **API keys**
section, verify your phone, and set the key as the `GHANTI_PERSONAL_KEY`
environment variable. Never paste the key into a shared config file.

**ChatGPT** — add a custom connector named Ghanti with
`https://ghanti.pi4labs.xyz/mcp`, choose **OAuth** (not No authentication),
then sign in to Ghanti and allow the `ghanti.call` scope. No API key to
paste: ChatGPT dynamically registers itself, Ghanti shows login + consent,
and the issued token rings only your verified phone.

**Claude Code** — run once, then restart Claude Code.

Windows (PowerShell):

```powershell
$env:GHANTI_PERSONAL_KEY="<new key>"
claude mcp add --transport http ghanti https://ghanti.pi4labs.xyz/mcp --header "Authorization: Bearer $env:GHANTI_PERSONAL_KEY"
```

macOS (Terminal/zsh) and Linux (bash/zsh):

```bash
export GHANTI_PERSONAL_KEY="<new key>"
claude mcp add --transport http ghanti https://ghanti.pi4labs.xyz/mcp --header "Authorization: Bearer $GHANTI_PERSONAL_KEY"
```

**Claude Desktop** — Customize > Connectors > Add > Add custom connector,
name it Ghanti, paste `https://ghanti.pi4labs.xyz/mcp`. Under Request headers
add `Authorization` with value `Bearer <new key>` (choose API key / No sign-in
if asked, not OAuth). Then Connect and turn Ghanti on in the chat's Connectors
menu. Claude connects from Anthropic's cloud, so the public URL works; a
localhost URL would not.

Fallback if your Claude Desktop has no custom-connector headers: add this to
`claude_desktop_config.json` (Settings > Developer > Edit Config) —
Windows `%APPDATA%\Claude\`, macOS `~/Library/Application Support/Claude/`,
Linux `~/.config/Claude/` — replace `<new key>`, fully restart Claude Desktop.
Needs Node.js; `mcp-remote` bridges to the same URL. Windows uses
`"command": "cmd", "args": ["/c", "npx", ...]`; macOS/Linux use
`"command": "npx", "args": ["-y", "mcp-remote", ...]`:

```json
{
  "mcpServers": {
    "ghanti": {
      "command": "cmd",
      "args": ["/c", "npx", "-y", "mcp-remote", "https://ghanti.pi4labs.xyz/mcp",
        "--header", "Authorization:${AUTH_HEADER}"],
      "env": { "AUTH_HEADER": "Bearer <new key>" }
    }
  }
}
```

**Codex** — add to `~/.codex/config.toml`, restart Codex:

```toml
[mcp_servers.ghanti]
url = "https://ghanti.pi4labs.xyz/mcp"
bearer_token_env_var = "GHANTI_PERSONAL_KEY"
```

**Cursor** — add to `~/.cursor/mcp.json` (all projects) or `.cursor/mcp.json`
(one project), restart Cursor:

```json
{
  "mcpServers": {
    "ghanti": {
      "url": "https://ghanti.pi4labs.xyz/mcp",
      "headers": { "Authorization": "Bearer ${env:GHANTI_PERSONAL_KEY}" }
    }
  }
}
```

**Any other MCP client** — remote HTTP server, same URL and header:

```json
{
  "mcpServers": {
    "ghanti": {
      "type": "http",
      "url": "https://ghanti.pi4labs.xyz/mcp",
      "headers": { "Authorization": "Bearer ${GHANTI_PERSONAL_KEY}" }
    }
  }
}
```

Clients that cannot set `Authorization` can send `X-API-Key: <key>` instead.
Testing the local backend? Swap the URL for `https://ghanti-dev.pi4labs.xyz/mcp`
while the Cloudflare tunnel and local backend are running.

Tools: `call_me`, `wait_for_result`, `answer_question`, `get_call_result`. Tell
your agent: "call me after you are done, stay in the wait_for_result loop, answer
my mid-call questions." Local stdio fallback: `python ghanti-backend/mcp/server.py`
with `GHANTI_URL` and `GHANTI_PERSONAL_KEY` set.
