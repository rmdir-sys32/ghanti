# Frontend

Plain HTML/CSS/JS only. No Next.js, React, or build step for
landing, login, or dashboard. The FastAPI backend serves the pages
from `ghanti-ui/` at `/ui/...` and injects share (OG/Twitter) meta
into the initial HTML, because crawlers do not run scripts.

## Pages

| File | Page |
| --- | --- |
| `landing.html` | `/` for signed-out visitors; signed-in users route to dashboard |
| `index.html` | `/demo` copy of landing |
| `login.html` | Login / signup (`?mode=signup`) / forgot (`?mode=forgot`) |
| `dashboard.html` + `dashboard.js` + `dashboard.css` | The app: sidebar sections, one view at a time |
| `reset-password.html` | Password reset landing |
| `console.html` | Hidden super-admin tables, generic Not found for others |
| `admin.html` | Legacy small page; check before touching or deleting |
| `demo.html` | Demo page |
| `waitlist/index.html` | Separate Vercel waitlist site, own CSS |

Design: Apple-style, light mode forced, Oat components where they
fit, logo Devanagari घ in red `#dd0426`. Follow the exact current
design; do not restyle while fixing behaviour. `DESIGN.md` at repo
root documents the visual system.

## Dashboard sections

Call log (default), Conversations/trace view, Connect (MCP client
tabs: ChatGPT, Claude Code, Claude Desktop, Codex, Cursor,
Generic, with OS tabs and copy buttons), API keys, Settings
(name, signed-in email, phone verification), Text test preview,
Tour replay. Sidebar icons are Phosphor; the guided tour is
vendored Driver.js (`ghanti-ui/vendor/driver/`).

## State and loading rules (learned the hard way)

- Neutral boot skeleton until auth + settings resolve. Never flash
  setup/Connect before the real section.
- No polling. Load once, refresh after actions. Settings and
  API-key lists are single-flight with short caches.
- Every async button: loader + disabled + pending text, timeout
  that re-enables, duplicate-submit guard. Shared `setBusy` helper
  in `dashboard.js`; reuse it, do not hand-roll spinners.
- Buttons for call/sample/text-test disable while a run is active.
- Cache-bust dashboard JS/CSS versions when they change, or users
  run stale code and report bugs you cannot reproduce.
- Beware inline scripts in `dashboard.html` colliding with
  `dashboard.js` globals; that once killed the whole inline script
  with a SyntaxError. Keep one source of truth per behaviour.
- Tour overlay must not capture clicks meant for the page.

## Editing UI safely

1. Re-read the exact current file first; the owner and other
   agents edit the same files. Surgical edits only.
2. Check which file the page actually loads (script tag + version
   query), not just the file you edited.
3. Verify on the exact address the user opens, hard refresh,
   mobile width included. Floating stickers must not cover text.
4. Believe the user's screenshot over your server-side check.
