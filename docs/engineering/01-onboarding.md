# Onboarding

## Repo map

```text
ghanti-backend/   FastAPI core (the product)
  app.py          wiring only: routers, CORS, /health, /mcp mount, pages
  config.py       env loading, no secrets in code
  schemas.py      request shapes (Pydantic), public API field names
  db.py           Neon Postgres storage + migrations (largest file)
  calls/          routes, logic, sarvam.py, ask.py, verification.py
  auth/           signup/login, OAuth 2.1, password reset
  admin/          waitlist join + hidden super-admin data routes
  remote_mcp.py   hosted MCP server mounted at /mcp
  mcp/server.py   local stdio MCP fallback
  tests/          pytest suites (24 files)
ghanti-ui/        plain HTML/CSS/JS: landing, login, dashboard, console
waitlist/         separate Vercel site for tryghanti.vercel.app
docs/             context, features, progress, these engineering docs
ghanti-plugin/    ChatGPT plugin manifest + icons
```

Legacy folders `ghanti-backend/controllers/`, `models/`, `src/` and
`migrate_to_neon.py` are leftovers/one-off rescue code. Do not build
new work there; ask before deleting.

## Run locally (first hour)

You need Python and a PostgreSQL database (Neon or local Postgres).
There is no zero-config demo: `DATABASE_URL` is required or startup
fails. Use a dedicated development database, never production.

```bash
cd ghanti-backend
python -m venv .venv
source .venv/bin/activate        # Windows: .\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
cp .env.example .env             # Windows: Copy-Item .env.example .env
python -m uvicorn app:app --host 127.0.0.1 --port 8000
```

Then open:

- `http://localhost:8000/health` — must show `ok: true`.
- `http://localhost:8000/ui/login.html` — sign up, open the dashboard.

`dry_run: true` in `/health` means Sarvam is not configured: trigger
requests are recorded but no phone rings. That is the safe default
for development. Real calls need the full Sarvam env set plus a
public HTTPS `PUBLIC_BASE_URL` (see
[../tunnel-local-test.md](../tunnel-local-test.md)) so Sarvam can
post results back.

## Environment names (values stay in `.env` only)

From `ghanti-backend/.env.example`. Names only, never values in docs,
chat, or commits.

| Group | Names | Notes |
| --- | --- | --- |
| App | `GHANTI_ENV`, `PUBLIC_BASE_URL`, `JWT_SECRET` | `GHANTI_ENV` is a label (`dev`/`prod`) |
| Database | `DATABASE_URL`, `DATABASE_URL_UNPOOLED` | Postgres required, no SQLite fallback |
| Sarvam | `SARVAM_API_KEY`, `SARVAM_ORG_ID`, `SARVAM_WORKSPACE_ID`, `SARVAM_APP_ID`, `SARVAM_APP_VERSION`, `SARVAM_CONNECTION_ID`, `AGENT_PHONE_NUMBER` | All needed for real calls; `/health` lists missing names |
| Owner/admin | `OWNER_NAME`, `OWNER_PHONE_NUMBER`, `ADMIN_EMAIL`, `GHANTI_MASTER_VERIFICATION_HASH` | Admin emails unlock the hidden console |
| Legacy key | `GHANTI_API_KEY` | Optional shared key check on `/api/ask`; personal keys are the normal path |
| Mail | `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_FROM`, `SMTP_USE_TLS` | Optional; without SMTP no reset email sends |
| Reset | `GHANTI_PASSWORD_RESET_TTL_MINUTES`, `GHANTI_PASSWORD_RESET_DEV_LOG` | Reset token lifetime / dev logging |
| Local MCP | `GHANTI_URL`, `GHANTI_PERSONAL_KEY` | Only for `mcp/server.py` stdio client |
| Tests | `TEST_DATABASE_URL` | Dedicated test DB; tests drop tables, never point at prod |

## First day checklist

1. Run backend, sign up locally, verify the dashboard loads.
2. Run one text test from the dashboard (no real call).
3. Read [call flow](04-call-flow.md) and trace it in
   `calls/logic.py:trigger_call`.
4. Run one test file (see [testing](11-testing.md)).
5. Pick an easy task from [contributing](13-contributing.md).

## Common first mistakes

- Editing a stale copy. There are three copies: PC folder, GitHub
  main, live VM/Vercel. Know which one you are changing.
- Restarting is required after backend changes; a stale process
  serves old logic and causes confusing bugs.
- Pointing local/tests at the production database. Do not.
