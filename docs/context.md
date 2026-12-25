# Ghanti context handoff
Date: 2026-12-26 IST. User Alien/Tabish. Hackathon Sarvam, ends 30 Dec 00:00 IST, last build 29 Dec. Track Open Initiative.

## Product
Ghanti: anything can ring you. Coding agent / webhook / embedded / fitness -> real phone call, spoken summary+question, voice reply back. MCP call_me + webhook POST {summary,question}. Sarvam Voice Agents+Bulbul+Saaras+105B. Waitlist live tryghanti.vercel.app, backend ghanti.pi4labs.xyz (VM old version).

## Rules from Alien (strict)
- Short simple English replies. Points. No long answers unless asked.
- All changes FIRST in PC folder E:\CODE\Hackathons\sarvam\ghanti only. Muse mirror ~/workspace/ghanti-starter. Read PC file before editing; Alien + another agent also edit there. NEVER overwrite whole file blindly. Only do exact task told. No extra UI redesign.
- Do not touch waitlist/. UI landing is copy only.
- Push/deploy ONLY when Alien explicitly says push. Local first, review, then push.
- Every code change: append timestamp IST log to docs/progress.md, sync to PC same turn. Read progress.md bottom lines only.
- docs/features.md: Completed / Progress only. Check it with every change; move finished features to Completed.
- Cheapest/free route. Demo call limit 7 total.
- Do not post publicly / reveal without explicit go. Public name Tabish @tabishcodes.
- No video generation unless explicitly asked.
- Skills: Alien tags @name, find in C:\Users\mohdt\.agents\skills\<name>\SKILL.md. 50 skills copied to ~/workspace/custom-skills (devrelay skipped).
- PC blocks writing .js/.bat/.ps1: write .txt, Alien renames. run.txt->run.bat, run-ps.txt->run.ps1.
- Believe Alien screenshot over server check.

## State
- Repo github.com/rmdir-sys32/ghanti public. Last push e256fa8 dashboard/JWT/SQLite MVC/docs. Later sample-call + sidebar/logo edits local only, NOT pushed. Dashboard UI was overwritten by Hackmuse, other agent version lost; Alien angry, do not spoil UI again.
- Backend FastAPI ghanti-backend/app.py, MVC models/store.py SQLite kv data/ghanti.db, controllers/calls.py, views=ghanti-ui. JWT login/signup, dashboard guard. Tests 3 passed.
- UI ghanti-ui/: index/landing copy, dashboard.html, login.html, logo.svg घ #dd0426, Oat CDN, Apple light design, collapsible sidebar.
- Call pipeline: POST /api/calls -> save SQLite -> Sarvam Instant Outbound -> phone rings -> webhook /webhook/sarvam transcript+user_response -> update record -> dashboard polls /api/calls. Sample: POST /api/sample-call saves hardcoded transcript record.
- Real call: Alien believes works. Transcript real recording pending; sample used for now.
- VM Oracle bluprnt 140.245.13.22, ghanti.pi4labs.xyz HTTPS, systemd ghanti, old backend (no signup). Deploy only on say.
- Leaderboard: posts 4pts x5/day tags @SarvamAI @SarvamForDevs #SarvamYearEndHackathon, commit 5/day, products 10/10/10/5, languages 2 each, live 10, demo 10, README 5. Checkpoint daily.
- Discord calling scan twice/day, sheet Sarvam Calling Projects, no direct competitor found 25 Dec.

## Next
Real call transcript / MCP test / Mayura+Prism / languages / conditions / deploy VM+push on say / posts+forms+checkpoint. Ask Alien, one task at a time.
