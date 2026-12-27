# Test local Ghanti with a stranger (ngrok)

> Preferred now: stable Cloudflare Tunnel, docs/tunnel-local-test.md
> (https://ghanti-dev.pi4labs.xyz, hostname never changes).
> This ngrok flow stays as backup.

No VM deploy needed. The stranger uses your PC backend through ngrok.
UI uses relative API URLs, so the same pages work on any origin.

## Alien: start it

1. Start backend locally (port 8000), as usual.
2. In a second terminal: `ngrok http 8000`
3. Copy the `https://....ngrok-free.app` URL ngrok prints.
4. Send the stranger: `<ngrok-url>/ui/login.html`
5. Keep both terminals open while they test.

## Stranger: test it

1. Open the link, Create account (name + email + password).
2. Follow the tour to Settings.
3. Enter name + phone with country code.
4. Either "Call me with a code" (real call)
   or the master code Alien gives you, then "Verify number" (no call).
5. Try Call log, Conversations, Connect, API keys, text test.

## Alien: ship an update mid-test

1. Edit files on PC as usual.
2. Restart the backend only. Do NOT restart ngrok.
3. Stranger hard-refreshes (`Ctrl+Shift+R`). Same link, new code.
4. If ngrok itself restarts, the free URL changes: send the new link.
5. Backend restart clears pending OTP codes and verification rate
   limits (in memory), so restart before the stranger verifies, not
   while they wait for a code.

## Notes

- No verification request limit and no demo/call limit. Your attempts do
  not block the stranger. Master code needs no call.
- Real Sarvam calls (including "Call me with a code"): the local
  backend needs the Sarvam env vars in `ghanti-backend/.env`
  (`SARVAM_API_KEY`, `SARVAM_ORG_ID`, `SARVAM_WORKSPACE_ID`,
  `SARVAM_APP_ID`, `SARVAM_APP_VERSION=2`, `SARVAM_CONNECTION_ID`,
  `AGENT_PHONE_NUMBER` — same values as the VM) AND
  `PUBLIC_BASE_URL=<ngrok-url>` (https, not localhost), then
  restart backend. Without them the call is dry-run and
  verification returns 503 naming the missing vars; check
  `<ngrok-url>/health` — `dry_run:false`, `sarvam_missing:[]`
  means real calls can ring. Text test / master code need no
  call and work without any of this. If Sarvam rejects with 401,
  the key is not valid for that org/workspace: it must be the
  Voice Agents workspace key (`sk_samvaad_...`, not a core `sk_`
  key) and org/workspace/app/connection/agent-number must be the
  exact same set as the VM `.env` — copy all of them together,
  restart backend, check `/health` shows
  `sarvam_key_is_voice_agents:true`.
- Database is Neon only (SQLite dead), one branch for now:
  **production**. Local backend (`GHANTI_ENV=dev`) and VM
  (`GHANTI_ENV=prod`) both use the production branch pooled
  `DATABASE_URL`; GHANTI_ENV is only a label, so stranger signups
  via ngrok land in production data, same as live. Backend
  refuses to start without `DATABASE_URL`; `/health` must show
  `env:dev`, `db:neon-postgres`.
- One-time local setup (Alien): copy the production branch pooled
  connection string into local `ghanti-backend/.env` as
  `DATABASE_URL=...` privately (never chat/commit); restart
  backend. Rescue old local data once with
  `python migrate_to_neon.py data/ghanti-dev.db` from
  `ghanti-backend/` (idempotent, prints counts only), then the
  .db files can be deleted.
- Anyone with the ngrok link can reach your local backend while it
  runs. Stop ngrok when the test ends.
