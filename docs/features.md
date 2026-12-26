# Ghanti Features
Read bottom for pending. Only Completed / Progress.

## Completed
- Waitlist landing live, signup storage
- UI landing copy, dashboard, login pages
- Two identical SQLite DBs (dev/prod), swap GHANTI_ENV in .env + restart
- FastAPI backend, Django-style feature folders (calls/ auth/ admin/ + db.py SQLite), deployed to VM 2026-12-26, not pushed
- Webhook trigger, MCP call_me
- Sarvam outbound call integration, 7-call limit
- Owner name/phone settings
- JWT login/signup, dashboard login redirect
- Sample transcript saved as call record
- Call log table, text status badges, View opens chat subpage (agent left red, user right)
- No event/conditions: coding agent calls only when owner explicitly asked, call request always rings (demo limit only blocker)
- MCP call_me context: coding agent preloads file snippet/diff/error, voice agent answers follow-ups from it
- Live mid-call question backend: /api/ask waits, MCP answer_question replies on same call
- MCP wait_for_result loop: coding agent handles pending_question, then final reply + transcript
- Waitlist table in SQLite + super admin console (hidden from normal users, logout)
- Real trace saved in DB (call_traces): every executed step with timestamp, text test + real call, shown in Calls View Trace, demo limit actual Sarvam calls only
- One call/test at a time: buttons disabled while running, backend 409 on duplicate sample/simulate/call, stale expiry
- Jerry-rigs cleared in touched flow: old ghanti.db + seed code removed, dashboard.js single source, per-call pending_questions table, no silent truncation, full UUIDs, legacy event column dropped, save_call upsert
- Permanent backend tests: tests/test_app.py, 21 passing
- Latest backend+UI deployed to VM ghanti.pi4labs.xyz, GHANTI_ENV=prod, ask_coding_agent tool saved in Sarvam v2 draft
- Remote MCP: Codex connects by URL https://ghanti.pi4labs.xyz/mcp, no clone/install, tools call_me/wait_for_result/answer_question
- Delete call log entries: Delete button per call with confirm, DELETE /api/calls/{id} removes call + trace + pending question
- Call log always shows full table (loading skeleton / No calls yet / error), Connect cards only on Connect page, cache-busted dashboard JS/CSS
- Root / serves styled landing page (CSS/logo via /ui/) with Sign up / Sign in buttons to login, no waitlist form; dashboard/login unchanged

- Neon Postgres live on VM (DATABASE_URL, migrated prod data, health neon-postgres)

- Console loads database once on page load, no auto-refresh polling; refresh page to reload

## Progress (pending, in order)
- DAY 2 MAJOR: voice agent testing without calls, use Sarvam Canvas test agent (Chat/Voice) + Tests tab simulated conversations + AI judge, cases in docs/voice-agent-tests.md. Do not build own simulator.
- Waitlist: import all 6 Blob rows (duplicates kept) + form saves both SQLite and Blob, code ready local, deploy/push pending
- Waitlist Google Sheet mirror: pushed, Apps Script + Vercel env pending
- Waitlist members API: pushed, WAITLIST_ADMIN_SECRET env pending
- Real call test + recording + Saaras transcript
- Dashboard lock / auth guard
- MCP test with real coding agent
- No Mayura/Prism: voice agent auto-translates, no urgency decision
- Indian languages in voice agent
- Multiple devices:
  - Each connection: name, own API key/webhook, own phone
  - Call log shows which device rang
- Commit/push on Alien say (VM deploy done 2026-12-26)
- Demo video, posts, forms, checkpoint daily

