# Auth and Security

## Identity types

| Caller | Credential | Checked where |
| --- | --- | --- |
| Dashboard user | JWT (HS256, `token_version` for revocation) | `auth/logic.py:jwt_email` |
| Coding agent / webhook | Personal API key `gh_...`, SHA-256 hash in `api_keys` | `calls/verification.py:identity` |
| ChatGPT / OAuth MCP client | OAuth 2.1 access token, scope `ghanti.call` | `auth/oauth.py:authenticate_access_token` |
| Sarvam webhook/tool | Call metadata matching + optional legacy shared key on `/api/ask` | `calls/logic.py:sarvam_result`, `calls/ask.py` |
| Super admin | Normal login + email in `ADMIN_EMAIL` | `auth/logic.py:require_admin` |

## API keys

- Generated in dashboard API keys section. Full key shown once.
- DB stores SHA-256 hash + masked prefix only.
- Every request hashes the presented key and looks up an active
  row. No cache: delete/revoke = `401` on the next request,
  including MCP, webhook, text test, and answer.
- Agent keys cannot manage keys. List/generate/delete need JWT.
- Another user listing/deleting your key gets `404`.

## OAuth (ChatGPT connector)

Minimal OAuth 2.1 authorization server in `auth/oauth.py`:
discovery at `/.well-known/oauth-protected-resource` and
`/.well-known/oauth-authorization-server`, dynamic client
registration, authorize with Ghanti login + consent, PKCE S256
required, exact redirect URI match, hashed codes/tokens, short
access token, refresh rotation, least scope `ghanti.call`.
MCP accepts OAuth token or personal key; unauthenticated `/mcp`
returns `401` with `WWW-Authenticate` pointing at discovery.

## Phone verification

- Signed-in user enters an Indian mobile (10 digits starting
  6/7/8/9), clicks "Call me with a code", Sarvam voice-calls a
  6-digit code (`secrets` module, 5-minute expiry, 5 tries,
  constant-time compare, replay dead, cross-account confirm fails).
- Number is held in memory only until confirm, then saved to
  `users.phone_number`. Provider failure saves nothing.
- Project calls, webhook, MCP, and text test all require the
  verified destination. Override numbers are rejected (`403`).
- Master verification code exists for owner testing: only a salted
  PBKDF2 hash is stored (`GHANTI_MASTER_VERIFICATION_HASH` env
  override), checked first, no call placed. Value is never in
  code, docs, or chat.
- **Rate limit truth:** the only enforced limit today is
  10 failed verification confirms per hour per account (`429`).
  There is no general API/call rate limit and no credits system.
  Do not claim otherwise in UI, docs, or submissions.
- One-worker limit: pending OTP is in memory. Backend restart
  clears it; do not restart between OTP call and verify. This is
  the main blocker to running multiple workers.

## Password reset

Forgot-password flow is live: generic no-enumeration response,
hashed one-use token (30 min default), reset revokes old JWTs
(`token_version` bump) and OAuth tokens, API keys kept.
**SMTP is not configured in production**, so no reset email
actually sends until `SMTP_*` env vars are set. Do not demo it
as working.

## Admin console

Hidden from normal users: admin link only if `/api/me` returns it
for an admin email, data APIs under neutral `/api/data/tables`,
non-admin gets `404`, page shows generic Not found. Phone masked,
`key_hash` hidden. Traces are currently open to all signed-in
accounts (own calls only) with a visible temporary warning.

## Threat notes for contributors

- Treat summary/question/context/transcript as private user data.
  Traces store them; keep traces owner-scoped and masked.
- Never log secrets, full phone numbers, or plain API keys.
- Webhook matching must never guess across owners (see ask loop).
- CORS is an allowlist (main site, tunnel, waitlist, localhost)
  plus tunnel regex. Do not widen to `*`.
- If a secret is pasted in chat or a screenshot, warn once, do not
  repeat/store it, and rotate only if the owner agrees.
