# Ghanti

Ghanti lets a coding agent or webhook call your verified phone, ask a question, and retrieve your spoken reply.

**Documentation: [ghanti-docs.pi4labs.xyz](https://ghanti-docs.pi4labs.xyz)** — onboarding, HLD/LLD, call flow, data model, security, testing, deployment, and contributing.

For example, a build finishes while you're away from your desk. Your agent calls to ask whether it should deploy. You can ask what changed, hear the agent's answer, and give your decision. Your agent decides how to act on the reply.

[Open Ghanti](https://ghanti.pi4labs.xyz/ui/login.html) · [Connect an agent](#connect-an-agent) · [Use a webhook](#use-a-webhook) · [Run locally](#run-locally) · [Run tests](#run-tests)

## Make your first call

1. [Sign up](https://ghanti.pi4labs.xyz/ui/login.html?mode=signup) or sign in. Ghanti is live on the main site; tryghanti.vercel.app keeps the waitlist page for now. Calls currently support verified Indian (+91) mobile numbers only. Forgot your password? Use **Forgot password?** on the login page to get a one-use reset link by email. Then open **Settings**. Enter your name and ten-digit Indian mobile number. Ghanti adds +91 automatically. Only Indian mobile numbers are supported.
2. Select **Call me with a code**. Enter the code you hear and select **Verify**. Project calls go only to the verified number on your account.
3. Open **Calls → Make a call**. Enter a short summary and a question, then select **Call me**. This places a real call when calling is configured.
4. Open **Calls → View** to review the transcript and reply. Open **Traces** to inspect the event trace for your own calls. Traces are temporarily open to all accounts for now and will be removed afterwards; you only ever see your own calls.

**Phone ownership.** Check the number before requesting a code. Once verified, the number stays linked to its first account even if that account changes numbers.

To try the conversation without dialing, use **Text test** on the same page. The sparkle button fills in three sample questions. Select **Run text test** to save a simulated conversation and inspect its trace. This is a preview feature.

## Dashboard tips

- After signup, Settings opens automatically. Use the help button to replay the tour. If your session expires, sign in again.
- On screens up to 640 pixels wide, **API keys** shows each key with labeled fields. The full key appears only when you generate it.
- Only one call or text test can run per account at a time. Refreshing the dashboard checks for an active operation.

## Connect an agent

The hosted MCP server uses Streamable HTTP. You can connect without cloning this repository.

| Client | How to authorize |
| --- | --- |
| [ChatGPT](#chatgpt) | Sign in with OAuth and approve access. |
| [Claude Code](#claude-code), [Claude Desktop](#claude-desktop), [Codex](#codex), [Cursor](#cursor) | Generate a personal key under **API keys**. Copy it when it appears and keep it private. |

You can reuse one key across clients. Deleting it revokes access for every client using it. The optional `client_name` on `call_me` identifies the app in the **Device** column. It is a self-reported label, so it cannot prove which physical device or person initiated the call.

### Try an agent prompt

> When the build finishes, call me with a summary and ask whether to deploy. Include your client name. Wait for my reply and answer any questions I ask during the call.

The agent starts with `call_me`, then loops on `wait_for_result` with the returned call ID. If you ask a follow-up, it uses `answer_question` and resumes waiting. It can retrieve the saved conversation with `get_call_result`.

### ChatGPT

Add a custom connector named Ghanti with
`https://ghanti.pi4labs.xyz/mcp`, choose **OAuth** (not No authentication),
then sign in to Ghanti and allow the `ghanti.call` scope. No API key to
paste: ChatGPT dynamically registers itself, Ghanti shows login + consent,
and the issued token rings only your verified phone.

### Claude Code

Run the command for your shell, then restart Claude Code. These commands expand the key into the saved header. Keep the resulting configuration private.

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

### Claude Desktop

Go to Customize > Connectors > Add > Add custom connector,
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

### Codex

Set `GHANTI_PERSONAL_KEY` in the environment that launches Codex. Add this block to `~/.codex/config.toml` and restart Codex.

```toml
[mcp_servers.ghanti]
url = "https://ghanti.pi4labs.xyz/mcp"
bearer_token_env_var = "GHANTI_PERSONAL_KEY"
```

### Cursor

Add to `~/.cursor/mcp.json` (all projects) or `.cursor/mcp.json`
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

### Other MCP clients

Use the remote HTTP endpoint and bearer header. Adapt the environment variable syntax to your client.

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

## Use a webhook

A script, device, or automation can call the same verified number. Set `GHANTI_PERSONAL_KEY` in the calling process. The following Bash example **places a real call**.

```bash
curl --fail-with-body https://ghanti.pi4labs.xyz/webhook/trigger \
  -H "Authorization: Bearer $GHANTI_PERSONAL_KEY" \
  -H "Content-Type: application/json" \
  -d '{"summary":"The staging build passed.","question":"Should I deploy it?","agent_name":"Build server"}'
```

Only `summary` is required. Omit `phone_number` so Ghanti uses the verified destination. The initial response contains the call's `id`. Use it to fetch the result after the call ends.

```bash
CALL_ID="<id from the trigger response>"
curl --fail-with-body "https://ghanti.pi4labs.xyz/api/calls/$CALL_ID" \
  -H "Authorization: Bearer $GHANTI_PERSONAL_KEY"
```

Check `status`, `user_response`, and `transcript`. If the call is still active, fetch the same record again. Sending another trigger requests another call.

## Run locally

Use Python with a virtual environment and a PostgreSQL database. The FastAPI app serves the dashboard and MCP endpoint together.

```bash
cd ghanti-backend
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
```

On Windows PowerShell, use `.\.venv\Scripts\Activate.ps1` for activation and `Copy-Item .env.example .env` to create the file. Preserve any existing `.env`.

Configure [the backend environment](ghanti-backend/.env.example) before starting the app.

| Setting | Purpose |
| --- | --- |
| `DATABASE_URL` | Required PostgreSQL connection string. Use a dedicated development database. `GHANTI_ENV=dev` only changes the environment label. |
| `JWT_SECRET` | A private, randomly generated signing secret for login sessions. |
| `SARVAM_API_KEY`, `SARVAM_ORG_ID`, `SARVAM_WORKSPACE_ID`, `SARVAM_APP_ID`, `SARVAM_APP_VERSION` | Credentials and voice agent configuration for live calls. |
| `SARVAM_CONNECTION_ID`, `AGENT_PHONE_NUMBER` | Outbound calling connection and caller number. |
| `PUBLIC_BASE_URL` | Public HTTPS origin for Sarvam callbacks and password-reset links. See the [local tunnel guide](docs/tunnel-local-test.md). |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_FROM`, `SMTP_USE_TLS` | Optional SMTP for forgot-password reset emails. Without `SMTP_HOST`, no reset email is sent. |

```bash
python -m uvicorn app:app --host 127.0.0.1 --port 8000
```

Open [local sign-in](http://localhost:8000/ui/login.html) or check [service health](http://localhost:8000/health). A `dry_run` result means no phone rang. Receiving a verification code by phone requires live calling.

For a local stdio MCP client, run `python mcp/server.py` from `ghanti-backend/` with `GHANTI_URL` and `GHANTI_PERSONAL_KEY` set for the same server.

## Run tests

From `ghanti-backend/`, install the test dependencies. Use Node.js for the JavaScript checks. On Windows, put PostgreSQL's `bin` directory on your PATH.

**Leave `TEST_DATABASE_URL` unset to use temporary PostgreSQL.** The test setup drops tables when an explicit test URL is supplied. Never use a shared or production database for tests.

Run each test file in a fresh process to isolate database state and the MCP session manager.

```bash
python -m pip install -r requirements-test.txt
for file in tests/test_*.py; do
  python -m pytest -q "$file" || exit 1
done
```

```powershell
python -m pip install -r requirements-test.txt
foreach ($file in Get-ChildItem tests/test_*.py) {
    python -m pytest -q $file.FullName
    if ($LASTEXITCODE -ne 0) { throw "Failed $file" }
}
```

## Project guide

- [Backend](ghanti-backend/) contains FastAPI routes, authentication, phone verification, call handling, PostgreSQL storage, and MCP tools.
- [Dashboard](ghanti-ui/) contains the HTML, CSS, JavaScript, and client icons. [DESIGN.md](DESIGN.md) documents the visual system.
- [Ghanti plugin](ghanti-plugin/) contains the ChatGPT plugin manifest and icons. The [standalone MCP configuration](ghanti-standalone-mcp.json) points to the hosted server.
- [Waitlist](waitlist/) is the separate tryghanti.vercel.app landing site; it keeps the waitlist form while the main site stays live.
- [Features](docs/features.md) tracks completed and planned work. [Progress](docs/progress.md) records changes in chronological order.
- [Engineering docs](https://ghanti-docs.pi4labs.xyz) ([source](docs/engineering/README.md)) explain the codebase for new joiners: onboarding, HLD/LLD, call flow, data model, security, testing, deployment, and contributing.

Built with Sarvam Voice Agents, Bulbul, Saaras, and Sarvam's 1.05B conversation model.
