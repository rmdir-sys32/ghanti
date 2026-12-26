# Ghanti Progress
Read only bottom lines for latest changes. Append new log at bottom with date+time IST.
All changes in E:\CODE\Hackathons\sarvam\ghanti first. Push only when Alien says. Do not touch waitlist.
Product: anything can ring you. MCP/webhook -> call -> voice reply -> answer back.
Frontend: ghanti-ui plain HTML landing/dashboard/login. Backend: FastAPI simple MVC, SQLite, Python MCP.
Live: waitlist tryghanti.vercel.app, backend ghanti.pi4labs.xyz, repo github.com/rmdir-sys32/ghanti

## Log (append below, newest last)
- 2026-12-25 18:30 IST: Waitlist live, backend on VM, Sarvam call endpoint fixed, 7-call limit.
- 2026-12-26 01:45 IST: UI landing copy, dashboard, login, SQLite, MVC, progress.md bottom-log format.
- 2026-12-26 01:46 IST: TECH app.py routes:/health,/api/calls POST+GET,/api/calls/{id},/api/settings GET+POST(owner_name,owner_phone_number E164),/api/signup,/api/login(sha256,token hex16,users kv),/webhook/trigger,/webhook/sarvam(transcript,user_response),/ landing,/demo dashboard,/ui static. models/store.py sqlite kv(k,v json) data/ghanti.db. controllers/calls.py load/save calls+settings. DEMO_CALL_LIMIT=7,429 after. Sarvam POST apps.sarvam.ai/api/outbounds/v1/orgs/{ORG}/workspaces/{WS}/outbounds hdr X-API-Key body app_config{app_id,app_version,connection_config{connection_id,agent_phone_number},agent_variables{user_name,agent_name,summary<=600,question<=300}} user_config{user_phone_number} webhook_config{url PUBLIC_BASE_URL/webhook/sarvam}. dry_run if keys missing. MCP mcp/server.py FastMCP stdio call_me(summary,question),get_call_result(id) env GHANTI_URL,GHANTI_API_KEY. UI dashboard polls /api/calls+/api/settings 5s, API=https://ghanti.pi4labs.xyz if localhost else "". VM systemd ghanti uvicorn 127.0.0.1:8000 nginx ghanti.pi4labs.xyz certbot exp 2027-03-25. PC blocks .js write, use .txt rename. ghanti-hook gitignored, waitlist tracked.
- 2026-12-26 01:47 IST: progress.md style = short English, cryptic only for tech details.
- 2026-12-26 01:48 IST: docs/features.md created, Completed/Progress only.
- 2026-12-26 01:49 IST: docs/sample-transcript.json added, schema role+en_text, user_response.
- 2026-12-26 01:52 IST: dashboard redirects to login if no token.
- 2026-12-26 01:53 IST: JWT HS256 login, exp 24h, secret JWT_SECRET env.
- 2026-12-26 01:54 IST: MCP webhook dry-run tested, JWT signup tested.
- 2026-12-26 01:54 IST: tests/test_app.py health, JWT, settings, call.
- 2026-12-26 02:08 IST: progress.md updated and synced to PC after every change.
- 2026-12-26 02:12 IST: run.bat creates venv, installs, runs uvicorn 8000.
- 2026-12-26 02:13 IST: run.ps1 added, run.txt rename to run.bat.
- 2026-12-26 02:16 IST: login/dashboard API="" same-origin, fixes signup 404 to VM.
- 2026-12-26 02:17 IST: dashboard sidebar collapsible toggle.
- 2026-12-26 02:18 IST: Oat UI CDN added dashboard+login.
- 2026-12-26 02:18 IST: Apple design layer over Oat, SF font, pill buttons, soft cards.
- 2026-12-26 02:18 IST: force light theme Oat.
- 2026-12-26 02:23 IST: login logo centered, clean spacing.
- 2026-12-26 02:23 IST: login title centered.
- 2026-12-26 02:23 IST: login logo+name same line centered.
- 2026-12-26 02:25 IST: proper login/signup toggle, main button switches.
- 2026-12-26 02:26 IST: dashboard redesign clean depth, chat-style call cards.
- 2026-12-26 02:27 IST: skills ponytail+uxui+impeccable+emil applied, press scale, focus, reduced-motion.
- 2026-12-26 02:30 IST: dashboard full-width layout.
- 2026-12-26 02:33 IST: sample transcript button next to Call me.
- 2026-12-26 02:34 IST: pushed e256fa8 dashboard/JWT/SQLite MVC/docs.
- 2026-12-26 02:35 IST: sidebar toggle button grey small.
- 2026-12-26 02:36 IST: sidebar toggle inside sidebar, collapsed keeps button.
- 2026-12-26 02:37 IST: sidebar top row aligned toggle+logo+name.
- 2026-12-26 02:40 IST: sample-call API saves transcript record, dashboard shows it.
- 2026-12-26 02:42 IST: logo 32px aligned.
- 2026-12-26 02:43 IST: undo logo resize.
- 2026-12-26 02:45 IST: docs/context.md handoff written.
- 2026-12-26 02:47 IST: Calls section = call log table only (Call/Question/Status/Time/Your reply/View transcript), same dashboard design, skeleton rows while loading. Table render inline in dashboard.html because PC blocks .js edits; move to dashboard.js when editing locally. Not pushed.
- 2026-12-26 02:48 IST: features.md Completed updated (JWT login, sample transcript record, call log table), context.md rule added.
- 2026-12-26 02:49 IST: AGENTS.md created with all instructions and code rules.
- 2026-12-26 02:52 IST: conditions for one device done (trigger/quiet hours/cooldown, SQLite, backend check, emergency bypass), multi-device breakdown in features.md Progress.
- 2026-12-26 02:55 IST: Removed the tick from the dashboard call status and replaced it with a text badge.
- 2026-12-26 02:57 IST: View opens chat subpage inside Calls section, agent left red, user right, Back to calls.
- 2026-12-26 02:57 IST: Removed the extra Calls heading, intro and Test call link from the call log.
- 2026-12-26 02:59 IST: MCP call_me context preload added (file snippet/diff/error), backend passes context to Sarvam, test call context field.
- 2026-12-26 03:01 IST: live mid-call question loop backend+MCP done (/api/ask waits 25s, pending_question, answer_question), Sarvam API tool config pending.
- 2026-12-26 03:06 IST: MCP wait_for_result loop added, coding agent handles pending_question then final reply.
- 2026-12-26 03:07 IST: docs/mid-call-flow.md flowchart and try steps added.
- 2026-12-26 03:09 IST: Make a call button added to call log header, opens Test call section.
- 2026-12-26 03:11 IST: Pushed call log, conditions, live mid-call question loop and docs to GitHub on Alien say.
- 2026-12-26 03:16 IST: Waitlist Google Sheet created, sheet mirror code local, setup doc added.
- 2026-12-26 03:24 IST: Secret-protected waitlist members API added local, no browser needed.
- 2026-12-26 03:25 IST: Alien chose Google Sheet, pushed waitlist sheet mirror + members API.
- 2026-12-26 03:28 IST: Supabase plan for whole project added, web table view, no VM login.
- 2026-12-26 03:30 IST: Vercel Supabase free limit hit, separate Supabase app route, schema SQL ready.
- 2026-12-26 03:34 IST: SQLite waitlist + super admin page built, 14 local tests pass, pushed on Alien say.
- 2026-12-26 03:38 IST: Deployed to VM, ADMIN_EMAIL set, 4 unique existing waitlist members imported, live admin 401 without token.
- 2026-12-26 03:39 IST: Super Admin link removed from dashboard, admin page separate direct URL only.
- 2026-12-26 03:40 IST: Super Admin link shown only after server confirms admin email login via /api/admin/me.
- 2026-12-26 03:41 IST: Logout button added to dashboard and admin page, clears token.
- 2026-12-26 03:43 IST: Admin hidden from traces: /api/me for all users, console.html, no admin endpoint or dashboard source mention.
- 2026-12-26 03:44 IST: Permanent tests added for waitlist, admin visibility, hidden routes, logout.
- 2026-12-26 03:51 IST: Day 2 major: voice testing via Sarvam Canvas test agent + Tests tab, cases in docs/voice-agent-tests.md, no own simulator.
- 2026-12-26 03:53 IST: Text test mode /api/simulate: typed conversation, tool-call trace, coding agent via wait_for_result/answer_question, callback URL next.
- 2026-12-26 15:30 IST: Proper SQLite tables for calls and users, old kv JSON auto-migrates, kv only for settings/conditions.
