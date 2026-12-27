# AGENTS.md — Ghanti

Instructions from Alien/Tabish for every agent working in this repo. Follow strictly.

## Read first
- `docs/context.md` — product, current state, next steps.
- `docs/features.md` — Completed / Progress only.
- `docs/progress.md` — read only the bottom lines for latest changes.
- Read the exact PC file before editing it. Alien and another agent also edit here.

## Product
- Ghanti: anything can ring you. Coding agent / webhook / embedded / fitness -> real phone call, spoken summary + question, voice reply back.
- MCP `call_me` + webhook `POST {summary, question}`.
- Sarvam Voice Agents + Bulbul + Saaras + the 1.05B conversation model. Prefer Sarvam tools where Sarvam provides them.
- Sarvam hackathon, Open Initiative. Ends 30 Dec 2026 00:00 IST; 29 Dec is last full build day.
- Waitlist live: tryghanti.vercel.app. Backend: ghanti.pi4labs.xyz (VM may run old version).

## Strict rules
- Only do the exact task Alien told. No extra features, no extra UI redesign.
- All changes FIRST in `E:\CODE\Hackathons\sarvam\ghanti\` on Alien's PC only.
- NEVER overwrite a whole file blindly. Small, surgical edits only. Preserve Alien's and other agents' changes.
- Do not touch `waitlist/`. The UI landing page is a copy only.
- Push/deploy ONLY when Alien explicitly says push/deploy. Local first, Alien reviews, then push.
- When told to push: proper commit name + proper description.
- Cheapest/free route always. Say the cost before spending credits or money.
- Demo call limit: 7 actual Sarvam calls only (sample/simulate/dry-run do not count). Do not waste real calls; use sample/hardcoded transcript unless Alien says real call.
- Place a real call only when the owner explicitly requests it. A request can fail, run in dry-run mode, or be blocked by an active call or the demo limit. Check the returned status before reporting success.
- Do not post publicly or reveal the idea without Alien's explicit go for that post.
- Public name: Tabish (@tabishcodes), not Alien.
- No video generation unless Alien explicitly asks.
- Believe Alien's screenshot/screen over a server-side check. A thing is done when it works on Alien's screen.
- Secrets/API keys/phone numbers go in local `.env` only, never pasted in chat, never committed.

## Docs with every change
- Every change: append one line to `docs/progress.md` in the exact existing format, newest at bottom:
  `- YYYY-MM-DD HH:MM IST: short change description.`
- Short simple English. Cryptic technical shorthand only where needed.
- Update `docs/features.md` with each change. Move finished work to `## Completed` and keep remaining tasks under `## Progress (pending, in order)`.
- Update both files locally in the same turn as every repository change, including documentation and configuration edits.

## How to write code here
- Keep it simple. Bare minimum that works is fine. Smallest working change; no over-engineering.
- Backend is the important core. UI is a small demo/dashboard.
- The FastAPI backend uses Django-style feature folders and Neon Postgres only (SQLite dead, no fallback).
  - `ghanti-backend/app.py` — app wiring only.
  - `ghanti-backend/calls/` — call routes, logic, Sarvam, ask loop.
  - `ghanti-backend/auth/` — signup/login logic + routes.
  - `ghanti-backend/admin/` — hidden admin routes.
  - `ghanti-backend/db.py` is Neon-only: `DATABASE_URL` is required or startup fails. One branch for now: local `GHANTI_ENV=dev` and VM `GHANTI_ENV=prod` both use the Neon production branch pooled `DATABASE_URL` (env is only a label, data shared).
  - Views = `ghanti-ui/` HTML.
- Python MCP runs remotely at `/mcp` via `ghanti-backend/remote_mcp.py` or locally via `ghanti-backend/mcp/server.py`. Use `call_me`, then loop on `wait_for_result`. Answer live questions with `answer_question` and read the saved result with `get_call_result`.
- Frontend: plain HTML/CSS/JS only for landing, login, dashboard. No Next.js, no React, no shadcn for the hackathon.
- Use Oat components (oat.ink) where they fit. Apple-style design, light mode forced.
- Follow the exact current UI design. Do not change the design unless Alien says so. Use the complete page properly; no ugly empty space.
- Logo: Devanagari घ, red `#dd0426`. Keep logo + Ghanti name aligned as in current files.
- Calls section shows only the call log, as a table. Columns/words can change when Alien says; design stays.
- Login must be a proper login system: signup/login toggle, JWT, dashboard redirects to login without token.
- Call pipeline: `POST /api/calls` -> save in the configured database -> Sarvam Instant Outbound -> phone rings -> `/webhook/sarvam` returns transcript + `user_response` -> update record -> dashboard shows call log + conversation.
- Sample transcript button stays next to Call me; sample saves a real call record via `POST /api/sample-call`.
- Test what you changed (existing tests / dry-run) before saying done. Name the exact file and place you changed, and give the refresh URL.

## PC limits
- This PC blocks Muse writing/editing `.js`, `.bat`, `.ps1` and similar scripts. Write `.txt` instead and tell Alien to rename (e.g. `run.txt` -> `run.bat`, `run-ps.txt` -> `run.ps1`).
- If table/render logic must change before a `.js` rename is possible, say so plainly; do not silently break the page.

## Skills
- Alien tags skills like `@ponytail`, `@impeccable`, `@emil-design`, `@uiuxprinciples`.
- Find them by name in `C:\Users\mohdt\.agents\skills\<name>\SKILL.md` and follow them for that task.

## Replies to Alien
- Short, simple English. Points. No long answers unless Alien asks for detail.
- Lead with done/not done + where to check. One task at a time.
