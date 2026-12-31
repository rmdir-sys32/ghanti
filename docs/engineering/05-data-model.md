# Data Model

Neon Postgres only. SQLite is dead; there is no fallback and
`DATABASE_URL` is required at startup. Proper tables, not JSON
blobs, except `kv` for single values.

## Tables (13)

| Table | Holds | Key points |
| --- | --- | --- |
| `users` | account: email, name, password hash, `phone_number`, `phone_verified_at`, `token_version` | Phone lives here, not in `kv` |
| `calls` | one call/test: owner_email, status, summary, question, context, attempt_id, user_response, transcript, duration, error | Owner-scoped reads |
| `call_traces` | ordered steps per call: created_at, step, detail | Phone masked, no secrets |
| `pending_questions` | mid-call question + answer per call | One row per call, owner-checked |
| `api_keys` | personal agent keys: user_id, owner_email, SHA-256 `key_hash`, masked prefix, label, created/last_used/revoked | Plain key shown once, never stored |
| `oauth_clients` | dynamically registered MCP clients | Redirect URIs exact-match |
| `oauth_codes` | authorization codes, hashed, short-lived | PKCE S256 challenge stored |
| `oauth_tokens` | access/refresh tokens, hashed | Refresh rotation |
| `password_reset_tokens` | hashed one-use reset tokens | 30 min default expiry |
| `phone_claims` | phone ownership claims | Verify current behaviour in code before relying on uniqueness claims |
| `verification_daily` | verification bookkeeping | Daily cap currently not enforced; see security doc |
| `waitlist` | waitlist emails | Mirrors public waitlist signups |
| `kv` | single values/settings | Legacy phone/key rows migrated out and deleted |

```mermaid
erDiagram
    users ||--o{ calls : owner_email
    users ||--o{ api_keys : owner_email
    users ||--o{ password_reset_tokens : email
    calls ||--o{ call_traces : call_id
    calls ||--o| pending_questions : call_id
    oauth_clients ||--o{ oauth_codes : client_id
    oauth_clients ||--o{ oauth_tokens : client_id
```

Relationships are mostly by email/call_id values, not foreign keys.
That keeps migrations simple but puts the burden on code: every
query must owner-filter. Treat a missing owner filter as a security
bug, not a style issue.

## Isolation rules

- `GET /api/calls`, detail, delete, sample, simulate, answer:
  identity required, owner-filtered. Another user's call = `404`.
- MCP tools resolve the owner from the key/OAuth token and enforce
  it in `get_call_result`, `wait_for_result`, `answer_question`.
- Active-call guard is per owner. One user's call never blocks
  another's.
- Super-admin console sees all tables by design, with phone masked
  and `key_hash` hidden. It is hidden from normal users entirely.

## Migrations

- `db.init_database()` runs once per process at startup, in one
  transaction under a Postgres advisory lock. Failure rolls back;
  next start retries. Request paths run zero DDL.
- Migrations are additive and idempotent: add column if missing,
  backfill, dedupe legacy rows (e.g. duplicate revoked API keys
  collapse to one, revoked stays revoked), then add unique index.
- Legacy `kv` rows for verified phones/agent keys backfill into
  `users`/`api_keys` on open, then delete. Orphan rows wait for
  signup. Newer column values are never overwritten.
- `migrate_to_neon.py` is a one-off SQLite rescue script. It is the
  only file allowed to read SQLite. Do not extend it.

## Changing the schema

1. Additive first: new column/table + backfill + code reads both.
2. Test migration on a throwaway Postgres (see testing doc).
3. Never point tests at production; test setup drops tables.
4. One Neon branch serves dev + prod today, so a bad migration is
   a production incident. Be conservative, ask before schema work.
