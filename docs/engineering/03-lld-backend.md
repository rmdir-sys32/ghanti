# Low-Level Design: Backend

Django-style feature folders: folders are jobs, not MVC theory.

## Module map

| File | Responsibility |
| --- | --- |
| `app.py` | Wiring only: lifespan DB init, CORS, `/mcp` auth middleware, `/health`, page serving with share meta, router includes |
| `config.py` | Load `.env`, expose settings, blank-value guards |
| `schemas.py` | Pydantic request shapes; field names are public API |
| `db.py` | Postgres storage, migrations, traces, pending questions, settings snapshot |
| `calls/routes.py` | HTTP layer for calls/settings/keys/ask/answer/simulate |
| `calls/logic.py` | `trigger_call`, `sarvam_result`, active-call guard, settings view |
| `calls/sarvam.py` | Sarvam outbound call request, missing-config detection, dry-run |
| `calls/ask.py` | Mid-call `ask_coding_agent`, `answer_question`, text `simulate` |
| `calls/verification.py` | Phone OTP, master code, API-key issue/identity, profile |
| `auth/logic.py` | Password hashing, hand-rolled HS256 JWT, admin check |
| `auth/oauth.py` | OAuth 2.1 for MCP clients (ChatGPT): discovery, DCR, PKCE, tokens |
| `auth/reset.py` | Forgot/reset password, optional SMTP send |
| `admin/routes.py` | Waitlist join, `/api/me`, hidden super-admin table views |
| `remote_mcp.py` | Hosted MCP tools, owner from request context |
| `mcp/server.py` | Local stdio MCP, calls backend HTTP with personal key |

## Request lifecycle (call trigger)

```mermaid
sequenceDiagram
    participant C as Client (MCP/webhook/UI)
    participant R as calls/routes.py
    participant L as calls/logic.py
    participant D as db.py / Neon
    participant S as calls/sarvam.py
    C->>R: POST /api/calls or /webhook/trigger
    R->>R: identity from JWT or personal key
    R->>L: trigger_call(request, owner)
    L->>L: verified +91 phone? active call? (403 / 409)
    L->>D: trace trigger_received, save call status=calling
    L->>S: place_sarvam_call(call, display_name)
    S-->>L: attempt_id or dry_run or error
    L->>D: trace response/error, save status
    L-->>C: call record + trace
```

Rules inside `trigger_call` worth memorising:

- Save the record **before** dialling, so the Sarvam webhook can
  always find it and the trace exists during the call.
- Text fields are stored and sent in full, never silently truncated.
- Sarvam failure still saves the record as `failed` with the error
  in the trace. The API returns the record, not a 500.
- One active call/test per owner: second trigger gets `409`.
  Stale `calling`/`pending` records stop blocking after 300s,
  `simulated` after 90s, so a lost webhook cannot lock an owner out.

## Error handling conventions

- `401` no/invalid identity or revoked key. `403` unverified or
  non-Indian destination. `404` other user's record (never confirm
  it exists). `409` duplicate active call/test. `429` only for
  repeated failed verification confirms (see security doc).
- Validation errors come from Pydantic schemas automatically.
- Provider errors are saved to the call record + trace with status
  category; secrets and full phone numbers never enter traces
  (phone is masked to last 4).

## Database access pattern

- `db.init_database()` runs migrations once per process at startup
  under a Postgres advisory lock. Per-request code opens plain
  connections with no DDL. Do not add DDL to request paths.
- `save_call` upserts one row. Never rewrite whole tables.
- Settings read uses one connection snapshot, not N queries.
- The dashboard does not poll. It loads once and refreshes after
  actions. Keep it that way; polling caused real load problems.

## Adding a backend feature

1. Schema in `schemas.py` if new input. Route in the feature
   folder's `routes.py`, logic beside it, storage in `db.py`.
2. Owner-scope every query. Test with a second account.
3. Add trace rows if it is part of a call's story.
4. Permanent test in `ghanti-backend/tests/`. Update progress +
   features docs in the same change.
