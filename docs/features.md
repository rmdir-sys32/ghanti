# Ghanti Features
Read bottom for pending. Only Completed / Progress.

## Completed

- Shared Ghanti links include Open Graph and X previews using PUBLIC_BASE_URL.

- Review branch only — multiple accounts can request codes and place sequential calls to the host phone without restarting. Approval stays in memory. Connect uses the tunnel origin. Review mode is opt-in with GHANTI_REVIEW_ONLY=1; the VM runs standard mode.

- The README covers first calls, MCP clients, webhook results, local setup and isolated tests.

- Regression tests cover current dashboard controls, device headings and isolated PostgreSQL on Windows.

- Device cells show only the client icon, with the name available on hover.

- Device icons are centered beneath the Device heading in the call log.

- Call log columns are centered vertically and horizontally, with Call text left aligned.

- Signed-in users can run Text test and view its trace during the hackathon. A warning explains the temporary preview.

- Dashboard HTML remains in one file with comments marking each section.

- Active calls and text tests disable run buttons across refreshes. The API rejects another active operation for the same owner.

- Text tests run without an artificial answer delay. Conversation uses the dashboard input styling and the verification action is labeled Verify.

- Text test includes a sparkle autofill button beside Conversation for a three-question sample transcript that fills the conversation without creating a call. Dashboard database labels and the Super Admin sidebar link are hidden.

- Collapsed navigation hides the Super Admin label while retaining its crown icon and accessible name.

- Call log Device column shows client logos and names, with a link icon for webhooks.

- API keys uses a borderless page layout aligned with Settings.

- Test call follows the unboxed Settings layout with responsive field columns.

- Call log retains column headings on mobile with horizontal scrolling. Test call has a phone icon and summaries omit the extra agent label.

- Text diagnostics are restricted to super admins. The sidebar uses a crown for Super Admin. Tables use borderless styling.

- Test call accepts a client name and saves it as the agent label for checking in the call log.

- Added regression tests for MCP client labels, table date formatting and logout confirmation. The tests mock call placement and exercise the dashboard helpers with Node.

- Test call uses responsive form sections and shared dashboard styling. Root DESIGN.md documents design tokens and layout guidance.

- MCP call_me accepts an optional client_name, saved as the agent label and shown in the call log. Shared API keys still identify the recipient. Client labels are self-reported.

- Call log displays the connection method in a separate color-coded column.

- Call log uses regular-weight summaries, compact source badges and spaced columns.

- Call log truncates summaries, badges sources and colors statuses. Questions and replies remain in View.

- Dashboard table dates use DD/MM/YYYY without times.

- Logout asks for confirmation before clearing the session.

- Collapsed desktop navigation retains section icons and uses a hamburger toggle.

- Settings uses an accent call button and enables Verify after a successful request and six entered digits. Call pickup is not tracked.

- Settings aligns with the dashboard and stacks account and verification fields on narrow screens.

- Dashboard tables and forms use centered width limits with aligned titles on large screens.

- Connect has a bounded reading column, section navigation and Copy page for all client and OS instructions.

- Connect keeps the icon-only copy action inside each webhook and MCP field.

- Header help button replays the dashboard tour. Automatic tours are remembered per account in the browser.

- Public copy corrected locally, not pushed: README names Sarvam's 1.05B conversation model (not 105B); landing FAQ no longer promises quiet hours/limits and says Ghanti calls only when the agent/system asks. tests/test_public_copy.py.
- Connect uses headings and numbered setup steps with compact client and OS selectors. Webhook sits above MCP and stays visible. OS tabs use local icons with names on hover and keyboard focus.

- Connect client tabs show icons with names on hover and keyboard focus. Claude Code uses its own local logo.
- Connect client tabs use local Claude, OpenAI, Codex, Cursor and MCP logos from LobeHub Icons.
- Responsive call log and conversations with grouped actions, readable summaries and labeled replies on small screens.
- Local dashboard: Phosphor API key delete control, grouped Connect tabs and responsive account and phone verification settings. Playwright verified conversation punctuation at 375, 745 and 1440 px.
- Stranger Test run 2026-12-27: stranger signed up unaided via local tunnel, verified phone by Sarvam voice OTP, hit verification/demo limits and tour-overlay click blocking; limits removed and overlay fixed after. Form/recording submission still unconfirmed (see Progress).
- Live state reconciled 2026-12-28: aa94e9d deployed demo-limit removal, MCP API keys/client tabs, submit/tour fixes, settings dedupe, trace timeline, loaders/timeouts, phone columns and Neon-only; acdf137 renamed MCP to Ghanti, 2f9eee9 added MCP icon, af86ebf fixed Connect tabs, 197f381 fixed dashboard flash, e271881 + 7bcec62 added/recorded ChatGPT OAuth. UI encoding fix remains local only, not pushed.
- ChatGPT MCP OAuth 2.1: discovery (protected-resource + authorization-server metadata), dynamic client registration with exact redirect URIs, Ghanti login + consent, PKCE S256, one-use hashed codes, hashed access/refresh tokens (expiry, rotation), scope ghanti.call, iss responses, WWW-Authenticate challenge; MCP accepts OAuth token for the consenting user alongside personal API key; oauth_clients/oauth_codes/oauth_tokens Neon tables; Connect ChatGPT tab + README. tests/test_oauth.py.
- MCP icon: remote + local stdio FastMCP icons=[Ghanti logo https://ghanti.pi4labs.xyz/ui/logo.svg] + website_url, initialize serverInfo carries icon; /favicon.svg + /favicon.ico serve same logo, dashboard/login icon link. tests/test_mcp.py initialize icon + favicon. Pushed + deployed live.
- Live: Connect tabs: client tabs (Claude Code/Desktop/Codex/Cursor/Generic/ChatGPT OAuth) + Windows/macOS/Linux OS tabs for shell commands and Claude Desktop fallback; small Copy under visible block; keyboard accessible, localStorage remembers client/OS; README shell variants; cache-bust connect-fix-20261227-2358, unselected tabs dark text, code blocks wrap/scroll. tests/test_mcp_clients.py static tests. Live deployed.
- Local: Connect Claude Desktop: custom connector (Customize > Connectors > Add custom connector, public MCP URL, Request headers Authorization Bearer) + claude_desktop_config.json mcp-remote fallback; small Copy button under every Connect block (Claude Code/Desktop/Codex/Cursor/generic), cache-bust claude-desktop-20261227-2330. tests/test_mcp_clients.py static tests. Local only, hard refresh dev tunnel.
- Local: Connect Claude Code install prominent first: Windows PowerShell $env:GHANTI_PERSONAL_KEY + claude mcp add --transport http header block with Copy Claude Code install button (inline handler, clipboard timeout, works before dashboard.txt rename; generic copy skips Claude box), Codex/Cursor/generic below, cache-bust claude-install-20261227-2324. tests/test_mcp_clients.py 5 static tests. Local only, hard refresh dev tunnel.
- Local: Connect MCP clients not Codex-only: dashboard Connect + README now give Claude Code (claude mcp add --transport http, Bearer ${GHANTI_PERSONAL_KEY} single-quoted), Codex (bearer_token_env_var), Cursor (~/.cursor/mcp.json, ${env:GHANTI_PERSONAL_KEY}), and generic remote-HTTP JSON; X-API-Key alternative, ghanti-dev tunnel URL note, never paste key in shared config. tests/test_mcp_clients.py static tests. Local only, hard refresh.
- Local: Settings Call me with a code click no longer eaten by Driver tour overlay (.driver-overlay pointer-events none, dimming stays); handler surfaces errors/immediate pending text, busy guard shows Already working, phone validated visibly; served-vs-PC byte check + jsdom click harness, tests/test_submit_buttons.py 7 static tests, cache-bust call-button-20261227-2320. Local only, rename dashboard.txt over dashboard.js + hard refresh.
- Local: /health build marker "2026-12-27-no-demo-limit" proves running backend loaded no-demo-limit code; absent/older = stale process restart. PC code verified no demo limit in verification/project path, dashboard.js is no-demo version. Local only, restart backend.
- Local: MCP server latest: remote /mcp + local stdio accept personal agent key (Authorization: Bearer <gh_ key> / X-API-Key, GHANTI_PERSONAL_KEY env for Codex/stdio), revoked key 401 next request, owner isolation on call_me/wait/answer/get, verified users.phone_number destination only (unverified 403), no event, no demo limit, per-owner active-call guard, tunnel hosts (ghanti-dev + PUBLIC_BASE_URL) allowed; Connect copy exact headers. tests/test_mcp.py 7 mocked tests pass. Local only, restart backend.
- Local: demo call limit removed completely: no 7-call cap in project or verification calls, no verification_calls_used counter, settings has no demo_call_limit and dashboard/demo show no limit text; calls_used remains actual placed project calls only and never blocks. Mocked many-call tests, no real call. Local only, restart backend + rename dashboard.txt over dashboard.js + hard refresh.
- Local: repeated /api/settings deduped: no 5s polling, settings single-flight + 30s cache (15s timeout) shared by dashboard + inline tour, inline fallbacks only when main dashboard.js missing/stale, API-keys list single-flight; backend settings one Neon connection (settings_snapshot, no DDL per request). tests/test_settings_dedupe.py 5 pass. Local only, rename dashboard.txt over dashboard.js + restart backend + hard refresh.
- Local: single spinner + request timeouts: Oat [aria-busy]::before spinner suppressed (was doubling with .spinner element), one centred spinner + pending text on every async button; every request aborts (login 15s, normal API 30s, call 60s, text test 45s, health 15s, copy 5s), error message shown, button re-enables, no infinite pending. tests/test_ui_loaders.py 6 static tests pass. Local only, rename dashboard.txt over dashboard.js + hard refresh; restart local backend to load Neon migration-lock fix if login hangs.
- Local: dead submit buttons fixed: inline dashboard.html script wrapped in IIFE (let verifyBusy collided with dashboard.js, killing requestVerificationCall so Settings Call me with a code did nothing/no network, also inline tour/API-keys handlers); Test call Call me no longer dropped by setBusy on withBusy-disabled button. jsdom click harness: call-code/verify/generate/call/sample/text-test/login all fire requests, zero JS errors. tests/test_submit_buttons.py 5 static tests. Local only, rename dashboard.txt over dashboard.js + hard refresh.
- Cloudflare Tunnel working for stranger/local testing: stable https://ghanti-dev.pi4labs.xyz -> PC localhost:8000, replacing ngrok 2-hour links; tunnel ghanti-dev created and DNS routed, health verified env dev/db neon-postgres/Sarvam ready. CORS allows ghanti-dev.pi4labs.xyz + *.trycloudflare.com (ngrok kept as backup); docs/tunnel-local-test.md + docs/cloudflared-config.example.yml + tunnel.txt start script (rename tunnel.bat). Local PUBLIC_BASE_URL=https://ghanti-dev.pi4labs.xyz; VM ghanti.pi4labs.xyz is separate live site.
- Local: trace logs structured timeline (not a table): Calls View Trace + text-test output share renderTrace, left line/dot, spaced step cards, muted time, colour-coded step chips (trigger blue, Sarvam/call red, tool purple, answer/done green, error red, sample gray), readable detail; CSS in dashboard.css + inline dashboard.html, cache-bust bumped. tests/test_trace_ui.py 3 static tests pass. Local only, rename dashboard.txt over dashboard.js + hard refresh.
- Live: Neon migrations once per process at startup under advisory lock, one transaction, rollback+retry on failure; plain autocommit connections per request, no ALTER TABLE per request (local+live concurrent traffic no longer queues on users lock). tests/test_db_migrations.py concurrent-open tests pass. Deployed VM ddccfd3, live health prod/neon.
- Live: loaders on every async button: disabled + spinner + pending text until response, re-enabled on success/error/timeout; verify, call-code, save settings, login, signup, make call, sample, text test, generate/delete/copy API key, view/delete call, copy snippet, tour; duplicate submit blocked. tests/test_ui_loaders.py 5 static tests pass. Deployed VM ddccfd3, setBusy live in dashboard.js/html (local PC still rename dashboard.txt over dashboard.js).
- Live: verification success flow fixed: code field no longer truncates master codes at 6 chars (maxlength 64, # allowed), verify/call buttons disabled while pending (no duplicate submit), success clears code + shows Saved ***last4 + opens Call log, backend duplicate verify with same saved number is idempotent 200 already-verified (wrong number still 400), success payload carries verified + masked number. 51 tests passed ephemeral Postgres, Sarvam mocked. Deployed VM ddccfd3 (local PC still rename dashboard.txt over dashboard.js).
- Neon only, SQLite dead, one branch for now: runtime requires DATABASE_URL (clear startup error, no fallback); local GHANTI_ENV=dev and VM GHANTI_ENV=prod both use the Neon production branch (env is only a label, data shared, no dev branch). Verified phone in users.phone_number + phone_verified_at columns. Verification request limit and demo call limit both removed completely (no cooldown/hourly/global/per-account/per-phone cap on requesting a code and no 7-call cap; master code needs no call).
- Local: stranger verification + ngrok local test: verification request limit removed completely (no cap at all on requesting a code; master code needs no call), CORS for *.ngrok-free.app / *.ngrok.io, relative UI URLs, docs/ngrok-local-test.md (backend 8000 + ngrok http 8000, updates = restart backend only, same link). Tests: Alien-exhausted/stranger + ngrok CORS, 43 passing. Local only, restart backend to load.
- Local: API keys sidebar section + persistent api_keys table (hash only, masked in table, full key shown once, tied to stable users.id; legacy kv keys migrated); validation hashes presented key and checks active row every request with no cache, so delete/revoke stops MCP/webhook/text-test/answer immediately with 401; per-user JWT-only list/generate/delete, last_used_at stamped; POST /api/api-keys route-registration regression test (authenticated generates, unauthenticated 401 not 404), /api/settings api_keys flag + dashboard 404 message expose a stale backend process (restart + hard refresh). Sidebar click opens section even with stale dashboard.js / setup gate timing (inline click + retry, headless proof). Duplicate legacy rows fixed: DB open dedupes api_keys to one row per owner+key_hash (active kept, revoked_at merged so revoked stays revoked), unique owner+hash index on Neon, legacy migration skips hashes already present; repeated-open + existing-duplicates tests added, 41 tests passing. Login for other people: relative API URLs only (no localhost in UI), Please wait + timeout + clear error on login page, CORS for public waitlist origin. Pushed and deployed to VM.
- Local: call log isolated per user (calls.owner_email; list/detail/delete/sample/text-test/answer identity + owner filter, other user's call 404; MCP get/wait/answer owner-enforced; legacy rows backfill to first configured admin else hidden, console sees all); Settings shows read-only Signed in as <email>. Pushed + deployed to VM.
- Local: authenticated Sarvam voice OTP, per-account verified destination and personal agent keys. Pending verification lives in memory on one worker.
- Local: master verification code in Settings (name + phone + code) verifies with no Sarvam call and bypasses the failed-confirm guard (checked first in confirm; wrong guesses still rate-limited; Settings verifies instead of requesting a call when a code is entered), also with pending OTP and empty saved name; salted hash only; /api/settings returns master_verification flag (absent = stale backend process, restart it). User confirmed master code working 2026-12-27.
- Local: signup Name field saved per user (users.name), used as dashboard display name, Settings prefill and Sarvam user_name; fallback User-<last5> from email hash only when no saved name.
- Dashboard opens Settings until the owner name and verified phone are saved. Driver.js tour starts at verification for new signup (name -> phone/code -> OTP), then Call log -> Conversations -> Connect after verified; each tour once per account in each browser; sidebar Tour button + ?tour=1 replay anytime for all users (setup if unverified, main if verified), signup redirects ?tour=1#settings, all sidebar icons Phosphor; landing root reroutes signed-in users to /ui/dashboard.html, signed out stays. Local only.
- Updated AGENTS.md for Neon, SQLite fallback, live MCP calls and documentation updates on every repo change.
- Real call verified after the 422 fix. The phone rang, the agent answered a follow-up about app.py on the same call, and MCP returned the response.
- Waitlist landing live, signup storage
- UI landing copy, dashboard, login pages
- Neon Postgres live (production branch): DATABASE_URL backend, VM data migrated (calls 2, users 3, waitlist 6, traces 21), health db neon-postgres (SQLite fallback since removed, see Neon-only line above)
- FastAPI backend, Django-style feature folders (calls/ auth/ admin/ + db.py), proper tables (calls/users/waitlist/call_traces/pending_questions, kv settings only), readable docstrings/comments, deployed to VM and pushed
- Webhook trigger, MCP call_me
- Sarvam outbound call integration, no call limit
- Owner name/phone settings
- JWT login/signup, dashboard login redirect
- Sample transcript saved as call record
- Call log table, text status badges, View opens chat subpage (agent left red, user right)
- No event/conditions: coding agent calls only when owner explicitly asked, call request always rings (active-call guard only)
- MCP call_me context: coding agent preloads file snippet/diff/error, voice agent answers follow-ups from it
- Live mid-call question backend: /api/ask waits, MCP answer_question replies on same call
- MCP wait_for_result loop: coding agent handles pending_question, then final reply + transcript
- Text test mode (/api/simulate): typed conversation, tool-call trace, coding agent via wait_for_result/answer_question, no phone call; requires verified phone like a real call (unverified/override = 403), mocked verification in tests
- Waitlist table (all 6 Blob rows imported, duplicates kept) + form dual-writes Blob and backend DB + super admin console (hidden from normal users, logout, full-width readable tables)
- Real trace saved in DB (call_traces): every executed step with timestamp, text test + real call, shown in Calls View Trace, calls_used actual placed project calls only
- One call/test at a time: buttons disabled while running, backend 409 on duplicate sample/simulate/call, stale expiry
- Jerry-rigs cleared in touched flow: old ghanti.db + seed code removed, dashboard.js single source, per-call pending_questions table, no silent truncation, full UUIDs, legacy event column dropped, save_call upsert
- Permanent backend tests: tests/test_app.py + tests/test_phone_verification.py + tests/test_api_keys.py + tests/test_phone_columns.py, 51 passing
- Local: verified phone in users.phone_number + users.phone_verified_at columns (migration-safe Neon); legacy kv verified-phone rows backfill on DB open then delete (orphans kept unread until account exists), OTP/master writes columns only, no kv phone fallback, Settings/console masked; kv call counter later removed with the demo limit. Pushed + deployed; phone columns live in Neon production, local data migrated (users 5->8, api_keys 0->1 active)
- Verification 503 now names the reason: missing Sarvam env vars listed (names only, PUBLIC_BASE_URL must be public https/ngrok URL not localhost), provider rejection status category, network failure; /health sarvam_missing + true dry_run; master code workaround in message; 401/403 detail names auth mismatch (Voice Agents sk_samvaad_ key + exact VM org/workspace/app/connection set), /health sarvam_key_is_voice_agents flag
- Latest backend+UI deployed to VM ghanti.pi4labs.xyz, GHANTI_ENV=prod, ask_coding_agent API tool committed in Sarvam agent v2 (answer field, 30s wait)
- Sarvam 422 outbound fix: https PUBLIC_BASE_URL, app_version 2, undefined context variable removed, Sarvam error body kept in trace, mock 422 test
- Sarvam Checkpoint 1 + Checkpoint 2 forms done; products Voice Agents + Bulbul + Saaras (1.05B model, not 105B)
- Remote MCP: Codex connects by URL https://ghanti.pi4labs.xyz/mcp, no clone/install, tools call_me/wait_for_result/answer_question
- Delete call log entries: Delete button per call with confirm, DELETE /api/calls/{id} removes call + trace + pending question
- Call log always shows full table (loading skeleton / No calls yet / error), Connect cards only on Connect page, cache-busted dashboard JS/CSS
- Root / serves styled landing page (CSS/logo via /ui/) with Sign up / Sign in buttons to login, no waitlist form; dashboard/login unchanged
- Console loads database once on page load, no auto-refresh polling; refresh page to reload
- Dashboard reload shows neutral boot skeleton until auth+settings load, no setup/Connect flash for verified users

- Dashboard UI text encoding clean: Back to calls arrow and punctuation use escapes, no mojibake in ghanti-ui (local, not pushed)

## Progress (pending, in order)
- Fix dashboard booting state after signup and check API key table overflow on mobile. See browser-test-report.md.
- Verify per-user call-log isolation on live with two accounts before public onboarding. Voice OTP already verified on stranger handset 2026-12-27.
- Check the saved transcript, user_response and trace for the verified call.
- Checkpoint 3 stranger test form/recording: confirm tally.so/r/X5qPvY submission (test run done 2026-12-27, submission unconfirmed)
- Callback URL for webhook systems: call ends -> POST user_response + transcript + call_id back to caller URL (device does fixed if/else action)
- Device summary layer: small model turns raw device data (e.g. soil=12%) into spoken summary + question before call
- Voice agent testing without calls: Sarvam Canvas test agent (Chat/Voice) + Tests tab simulated conversations + AI judge, cases in docs/voice-agent-tests.md (remove stale emergency case). Do not build own simulator.
- Dashboard lock / auth guard for general APIs (MCP API key skipped by Alien 2026-12-27)
- Indian languages in voice agent
- Multiple devices:
  - Each connection: name, own API key/webhook, own phone
  - Call log shows which device rang
- Waitlist Google Sheet mirror: pushed, Apps Script + Vercel env pending
- Waitlist members API: pushed, WAITLIST_ADMIN_SECRET env pending
- Local PC sync: rename ghanti-ui/dashboard.txt -> dashboard.js if stale; local .env GHANTI_ENV=dev, PUBLIC_BASE_URL=https://ghanti-dev.pi4labs.xyz, production-branch DATABASE_URL; restart backend + cloudflared tunnel for local testing
- Demo video, posts, forms, checkpoint daily

- Standard verification reserves each non-owner phone number for its first account, even after a phone change. The configured host number can be shared.
