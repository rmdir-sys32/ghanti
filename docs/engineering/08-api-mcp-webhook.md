# API, MCP, and Webhook Contracts

Base URL production: `https://ghanti.pi4labs.xyz`.
Auth: `Authorization: Bearer <JWT or gh_ key>` or `X-API-Key: <gh_ key>`.

## Core call request

`POST /api/calls` (dashboard/MCP path) and `POST /webhook/trigger`
(any system/device) accept the same body (`schemas.py:CallRequest`):

```json
{
  "summary": "Build finished. 42 tests pass, 1 warning in auth.",
  "question": "Should I merge, or fix the warning first?",
  "context": "Optional file snippet / diff / error for follow-ups",
  "agent_name": "coding agent",
  "source": "webhook"
}
```

- `summary` required, spoken aloud: keep under 3 sentences.
- `question` optional decision to ask. `context` optional preload.
- `phone_number` must be empty or equal the verified number;
  anything else is `403`. There is no way to call arbitrary numbers.
- Response: full call record including `id`, `status`, `trace`.
- Errors: `401` identity, `403` unverified destination,
  `409` another call/test already running for this owner.

```bash
curl -X POST https://ghanti.pi4labs.xyz/webhook/trigger \
  -H "Authorization: Bearer $GHANTI_PERSONAL_KEY" \
  -H "Content-Type: application/json" \
  -d '{"summary":"Deploy done.","question":"Ship it?"}'
```

## Read results

- `GET /api/calls` — own call log, newest first, with traces.
- `GET /api/calls/{id}` — one own call; other user's id = `404`.
- `DELETE /api/calls/{id}` — delete own call + trace + pending.
- `POST /api/answer` — `{answer, call_id}` answers a pending
  mid-call question. Identity required, owner-checked.
- `POST /api/simulate` — text test, same pipeline, no phone call.
- `POST /api/sample-call` — saves the sample transcript record.

## MCP tools (`/mcp`, remote; stdio fallback in `mcp/server.py`)

| Tool | Args | Returns |
| --- | --- | --- |
| `call_me` | `summary`, `question=""`, `context=""`, `client_name=""` | call record with `call_id` |
| `wait_for_result` | `call_id`, `timeout_seconds=20` (max 25) | final result, `pending_question`, or `waiting: true` |
| `answer_question` | `answer`, `call_id=""` | `{ok: true}` |
| `get_call_result` | `call_id` | status, `user_response`, transcript |

Agent contract: call only when the owner explicitly asked to be
called. Then loop `wait_for_result`; on `pending_question`, answer
with `answer_question` and wait again. Known gap: no-answer is not
a terminal status in `wait_for_result` yet (see call flow doc);
agents should also check `get_call_result` status.

Client setup snippets (Claude Code/Desktop, Codex, Cursor,
ChatGPT OAuth, generic JSON) live in the dashboard Connect page
and root README. Do not fork them into docs; link instead.

## Sarvam-facing endpoints (not for clients)

- `POST /webhook/sarvam` — Sarvam posts call outcome; matched by
  `ghanti_call_id` metadata, else `attempt_id`. OTP verification
  calls (`otp-` ids) are acknowledged and ignored here.
- `POST /api/ask` — Sarvam voice agent's `ask_coding_agent` tool.
  Body carries `question` (or transcript fallback). Response is
  always `{"answer": "..."}` within ~25s, including timeouts.

## Account endpoints

`POST /api/signup`, `POST /api/login`, `POST /api/forgot-password`,
`POST /api/reset-password`, `GET /api/me`, `GET /api/settings`,
`POST /api/settings`, `PATCH /api/settings/name`,
`POST /api/settings/verify` (start/confirm phone verification),
`GET/POST /api/api-keys`, `DELETE /api/api-keys/{id}`,
`POST /api/waitlist`, `GET /health`.

`GET /health` returns `ok`, `build` marker, `dry_run`,
`sarvam_missing` (names only), `sarvam_key_is_voice_agents`,
`env`, `db`. Use it to prove which code a process is running.
