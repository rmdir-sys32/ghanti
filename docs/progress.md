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
