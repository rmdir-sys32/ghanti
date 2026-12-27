# Ghanti Features
Read bottom for pending. Only Completed / Progress.

## Completed
- Waitlist landing live, signup storage
- UI landing copy, dashboard, login pages
- Neon Postgres live (production branch): DATABASE_URL backend, SQLite fallback, VM data migrated (calls 2, users 3, waitlist 6, traces 21), health db neon-postgres; two SQLite DBs (dev/prod) remain fallback, swap GHANTI_ENV in .env + restart
- FastAPI backend, Django-style feature folders (calls/ auth/ admin/ + db.py), proper tables (calls/users/waitlist/call_traces/pending_questions, kv settings only), readable docstrings/comments, deployed to VM and pushed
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
- Text test mode (/api/simulate): typed conversation, tool-call trace, coding agent via wait_for_result/answer_question, no phone call, demo limit not counted
- Waitlist table (all 6 Blob rows imported, duplicates kept) + form dual-writes Blob and backend DB + super admin console (hidden from normal users, logout, full-width readable tables)
- Real trace saved in DB (call_traces): every executed step with timestamp, text test + real call, shown in Calls View Trace, demo limit actual Sarvam calls only
- One call/test at a time: buttons disabled while running, backend 409 on duplicate sample/simulate/call, stale expiry
- Jerry-rigs cleared in touched flow: old ghanti.db + seed code removed, dashboard.js single source, per-call pending_questions table, no silent truncation, full UUIDs, legacy event column dropped, save_call upsert
- Permanent backend tests: tests/test_app.py, 24 passing
- Latest backend+UI deployed to VM ghanti.pi4labs.xyz, GHANTI_ENV=prod, ask_coding_agent API tool committed in Sarvam agent v2 (answer field, 30s wait)
- Sarvam 422 outbound fix: https PUBLIC_BASE_URL, app_version 2, undefined context variable removed, Sarvam error body kept in trace, mock 422 test
- Sarvam Checkpoint 1 + Checkpoint 2 forms done; products Voice Agents + Bulbul + Saaras (1.05B model, not 105B)
- Remote MCP: Codex connects by URL https://ghanti.pi4labs.xyz/mcp, no clone/install, tools call_me/wait_for_result/answer_question
- Delete call log entries: Delete button per call with confirm, DELETE /api/calls/{id} removes call + trace + pending question
- Call log always shows full table (loading skeleton / No calls yet / error), Connect cards only on Connect page, cache-busted dashboard JS/CSS
- Root / serves styled landing page (CSS/logo via /ui/) with Sign up / Sign in buttons to login, no waitlist form; dashboard/login unchanged
- Console loads database once on page load, no auto-refresh polling; refresh page to reload

## Progress (pending, in order)
- Real call retest after 422 fix: phone rings, mid-call question answered on same call, transcript + user_response + trace saved, demo count +1 only (not yet confirmed)
- Checkpoint 3 stranger test: stranger tries Ghanti unaided, short recording, where stuck, one fix; due 2026-12-27 23:59 IST, tally.so/r/X5qPvY
- Callback URL for webhook systems: call ends -> POST user_response + transcript + call_id back to caller URL (device does fixed if/else action)
- Device summary layer: small model turns raw device data (e.g. soil=12%) into spoken summary + question before call
- Voice agent testing without calls: Sarvam Canvas test agent (Chat/Voice) + Tests tab simulated conversations + AI judge, cases in docs/voice-agent-tests.md (remove stale emergency case). Do not build own simulator.
- README fix: Sarvam 105B -> 1.05B wording
- Dashboard lock / auth guard for general APIs (MCP API key skipped by Alien 2026-12-27)
- Indian languages in voice agent
- Multiple devices:
  - Each connection: name, own API key/webhook, own phone
  - Call log shows which device rang
- Waitlist Google Sheet mirror: pushed, Apps Script + Vercel env pending
- Waitlist members API: pushed, WAITLIST_ADMIN_SECRET env pending
- Local PC sync: rename ghanti-ui/dashboard.txt -> dashboard.js, GHANTI_ENV/DATABASE_URL in local .env, restart backend
- Demo video, posts, forms, checkpoint daily

