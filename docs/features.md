# Ghanti Features
Read bottom for pending. Only Completed / Progress.

## Completed
- Local: Neon migrations once per process at startup under advisory lock, one transaction, rollback+retry on failure; plain autocommit connections per request, no ALTER TABLE per request (local+live concurrent traffic no longer queues on users lock). tests/test_db_migrations.py concurrent-open tests pass. Local only, restart backend to load.
- Local: loaders on every async button: disabled + spinner + pending text until response, re-enabled on success/error/timeout; verify, call-code, save settings, login, signup, make call, sample, text test, generate/delete/copy API key, view/delete call, copy snippet, tour; duplicate submit blocked. tests/test_ui_loaders.py 5 static tests pass. Local only, hard refresh (rename dashboard.txt over dashboard.js; inline fallback works before rename).
- Local: verification success flow fixed: code field no longer truncates master codes at 6 chars (maxlength 64, # allowed), verify/call buttons disabled while pending (no duplicate submit), success clears code + shows Saved ***last4 + opens Call log, backend duplicate verify with same saved number is idempotent 200 already-verified (wrong number still 400), success payload carries verified + masked number. 51 tests passed ephemeral Postgres, Sarvam mocked. Local only, restart backend + hard refresh (rename dashboard.txt over dashboard.js; inline fallback works before rename).
- Neon only, SQLite dead, one branch for now: runtime requires DATABASE_URL (clear startup error, no fallback); local GHANTI_ENV=dev and VM GHANTI_ENV=prod both use the Neon production branch (env is only a label, data shared, no dev branch). Verified phone in users.phone_number + phone_verified_at columns. Verification request limit removed completely (no cooldown/hourly/global/per-account/per-phone cap on requesting a code; master code bypasses all limits, demo actual-call limit unchanged).
- Local: stranger verification + ngrok local test: verification request limit removed completely (no cap at all on requesting a code; master code bypasses all limits), CORS for *.ngrok-free.app / *.ngrok.io, relative UI URLs, docs/ngrok-local-test.md (backend 8000 + ngrok http 8000, updates = restart backend only, same link). Tests: Alien-exhausted/stranger + ngrok CORS, 43 passing. Local only, restart backend to load.
- Local: API keys sidebar section + persistent api_keys table (hash only, masked in table, full key shown once, tied to stable users.id; legacy kv keys migrated); validation hashes presented key and checks active row every request with no cache, so delete/revoke stops MCP/webhook/text-test/answer immediately with 401; per-user JWT-only list/generate/delete, last_used_at stamped; POST /api/api-keys route-registration regression test (authenticated generates, unauthenticated 401 not 404), /api/settings api_keys flag + dashboard 404 message expose a stale backend process (restart + hard refresh). Sidebar click opens section even with stale dashboard.js / setup gate timing (inline click + retry, headless proof). Duplicate legacy rows fixed: DB open dedupes api_keys to one row per owner+key_hash (active kept, revoked_at merged so revoked stays revoked), unique owner+hash index on Neon, legacy migration skips hashes already present; repeated-open + existing-duplicates tests added, 41 tests passing. Login for other people: relative API URLs only (no localhost in UI), Please wait + timeout + clear error on login page, CORS for public waitlist origin. Pushed and deployed to VM.
- Local: call log isolated per user (calls.owner_email; list/detail/delete/sample/text-test/answer identity + owner filter, other user's call 404; MCP get/wait/answer owner-enforced; legacy rows backfill to first configured admin else hidden, console sees all); Settings shows read-only Signed in as <email>. Pushed + deployed to VM.
- Local: authenticated Sarvam voice OTP, per-account verified destination and personal agent keys. Pending verification lives in memory on one worker.
- Local: master verification code in Settings (name + phone + code) verifies with no Sarvam call and bypasses verification-call, demo-call and failed-confirm limits (checked first in confirm; wrong guesses still rate-limited; Settings verifies instead of requesting a call when a code is entered), also with pending OTP and empty saved name; salted hash only; /api/settings returns master_verification flag (absent = stale backend process, restart it). User confirmed master code working 2026-12-27.
- Local: signup Name field saved per user (users.name), used as dashboard display name, Settings prefill and Sarvam user_name; fallback User-<last5> from email hash only when no saved name.
- Dashboard opens Settings until the owner name and verified phone are saved. Driver.js tour starts at verification for new signup (name -> phone/code -> OTP), then Call log -> Conversations -> Connect after verified; each tour once per account in each browser; sidebar Tour button + ?tour=1 replay anytime for all users (setup if unverified, main if verified), signup redirects ?tour=1#settings, all sidebar icons Phosphor; landing root reroutes signed-in users to /ui/dashboard.html, signed out stays. Local only.
- Updated AGENTS.md for Neon, SQLite fallback, live MCP calls and documentation updates on every repo change.
- Real call verified after the 422 fix. The phone rang, the agent answered a follow-up about app.py on the same call, and MCP returned the response.
- Waitlist landing live, signup storage
- UI landing copy, dashboard, login pages
- Neon Postgres live (production branch): DATABASE_URL backend, VM data migrated (calls 2, users 3, waitlist 6, traces 21), health db neon-postgres (SQLite fallback since removed, see Neon-only line above)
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
- Text test mode (/api/simulate): typed conversation, tool-call trace, coding agent via wait_for_result/answer_question, no phone call, demo limit not counted; requires verified phone like a real call (unverified/override = 403), mocked verification in tests
- Waitlist table (all 6 Blob rows imported, duplicates kept) + form dual-writes Blob and backend DB + super admin console (hidden from normal users, logout, full-width readable tables)
- Real trace saved in DB (call_traces): every executed step with timestamp, text test + real call, shown in Calls View Trace, demo limit actual Sarvam calls only
- One call/test at a time: buttons disabled while running, backend 409 on duplicate sample/simulate/call, stale expiry
- Jerry-rigs cleared in touched flow: old ghanti.db + seed code removed, dashboard.js single source, per-call pending_questions table, no silent truncation, full UUIDs, legacy event column dropped, save_call upsert
- Permanent backend tests: tests/test_app.py + tests/test_phone_verification.py + tests/test_api_keys.py + tests/test_phone_columns.py, 51 passing
- Local: verified phone in users.phone_number + users.phone_verified_at columns (migration-safe Neon); legacy kv verified-phone rows backfill on DB open then delete (orphans kept unread until account exists), OTP/master writes columns only, no kv phone fallback, Settings/console masked; kv left with verification_calls_used counter only. Pushed + deployed; phone columns live in Neon production, local data migrated (users 5->8, api_keys 0->1 active)
- Verification 503 now names the reason: missing Sarvam env vars listed (names only, PUBLIC_BASE_URL must be public https/ngrok URL not localhost), provider rejection status category, network failure; /health sarvam_missing + true dry_run; master code workaround in message; 401/403 detail names auth mismatch (Voice Agents sk_samvaad_ key + exact VM org/workspace/app/connection set), /health sarvam_key_is_voice_agents flag
- Latest backend+UI deployed to VM ghanti.pi4labs.xyz, GHANTI_ENV=prod, ask_coding_agent API tool committed in Sarvam agent v2 (answer field, 30s wait)
- Sarvam 422 outbound fix: https PUBLIC_BASE_URL, app_version 2, undefined context variable removed, Sarvam error body kept in trace, mock 422 test
- Sarvam Checkpoint 1 + Checkpoint 2 forms done; products Voice Agents + Bulbul + Saaras (1.05B model, not 105B)
- Remote MCP: Codex connects by URL https://ghanti.pi4labs.xyz/mcp, no clone/install, tools call_me/wait_for_result/answer_question
- Delete call log entries: Delete button per call with confirm, DELETE /api/calls/{id} removes call + trace + pending question
- Call log always shows full table (loading skeleton / No calls yet / error), Connect cards only on Connect page, cache-busted dashboard JS/CSS
- Root / serves styled landing page (CSS/logo via /ui/) with Sign up / Sign in buttons to login, no waitlist form; dashboard/login unchanged
- Console loads database once on page load, no auto-refresh polling; refresh page to reload

## Progress (pending, in order)
- Deploy and test voice OTP on a handset with consent. Deploy per-user call-log isolation (local done) and verify on live with two accounts before public onboarding.
- Check the saved transcript, user_response and trace for the verified call. Confirm the demo counter increased by exactly one.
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
- Local PC sync: rename ghanti-ui/dashboard.txt -> dashboard.js if stale; add production-branch DATABASE_URL + GHANTI_ENV=dev to local ghanti-backend/.env privately, restart backend, stranger hard-refreshes same ngrok link
- Demo video, posts, forms, checkpoint daily

