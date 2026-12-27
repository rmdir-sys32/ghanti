# Test local Ghanti with a stranger (Cloudflare Tunnel)

Stable public link to the PC backend, replacing ngrok:
**https://ghanti-dev.pi4labs.xyz** -> `http://localhost:8000` on HackTop.
No VM deploy needed for local updates. UI uses relative API URLs, so
the same pages work on any origin. `pi4labs.xyz` DNS is already on
Cloudflare, so the named tunnel gets this fixed hostname (free).

## One-time setup (Alien, on HackTop)

`cloudflared` is already installed
(`C:\Program Files (x86)\cloudflared\cloudflared.exe`) and
`C:\Users\mohdt\.cloudflared\` already has a login cert. Run once
in PowerShell (add cloudflared to PATH first, or use the full path):

```powershell
cloudflared tunnel login
```

Pick the `pi4labs.xyz` zone in the browser. Skip this if the
existing cert is already for pi4labs.xyz (the next commands fail
with a zone error if it is not). Then:

```powershell
cloudflared tunnel create ghanti-dev
cloudflared tunnel route dns ghanti-dev ghanti-dev.pi4labs.xyz
```

`create` prints a tunnel ID and saves credentials to
`C:\Users\mohdt\.cloudflared\<tunnel-id>.json` (secret, never
commit or paste it). Copy `docs/cloudflared-config.example.yml` to
`C:\Users\mohdt\.cloudflared\config.yml` and replace
`<tunnel-id>` with the printed ID (both places). Verify:

```powershell
cloudflared tunnel ingress validate
cloudflared tunnel list
```

## Every test session (Alien)

1. Start backend locally (port 8000), as usual.
2. Start the tunnel, either double-click `tunnel.bat`
   (rename `tunnel.txt` to `tunnel.bat` once) or run:
   `cloudflared tunnel run ghanti-dev`
3. Send the stranger: https://ghanti-dev.pi4labs.xyz/ui/login.html
4. Keep backend + tunnel terminals open while they test.

Fallback if named-tunnel setup is blocked (no login, random URL
that changes every run, same as ngrok free):
`cloudflared tunnel --url http://localhost:8000` prints a
`https://....trycloudflare.com` URL.

## Stranger: test it

1. Open the link, Create account (name + email + password).
2. Follow the tour to Settings.
3. Enter name + phone with country code.
4. Either "Call me with a code" (real call)
   or the master code Alien gives you, then "Verify number" (no call).
5. Try Call log, Conversations, Connect, API keys, text test.

## Alien: ship an update mid-test

1. Edit files on PC as usual.
2. Restart the backend only. Do NOT restart the tunnel.
3. Stranger hard-refreshes (`Ctrl+Shift+R`). Same link, new code.
4. The hostname never changes, even if cloudflared restarts.
5. Backend restart clears pending OTP codes (in memory), so restart
   before the stranger verifies, not while they wait for a code.

## Notes

- No verification request limit and no demo/call limit. Master code
  needs no call.
- Real Sarvam calls (including "Call me with a code"): the local
  backend needs the Sarvam env vars in `ghanti-backend/.env`
  (`SARVAM_API_KEY`, `SARVAM_ORG_ID`, `SARVAM_WORKSPACE_ID`,
  `SARVAM_APP_ID`, `SARVAM_APP_VERSION=2`, `SARVAM_CONNECTION_ID`,
  `AGENT_PHONE_NUMBER` — same values as the VM) AND
  `PUBLIC_BASE_URL=https://ghanti-dev.pi4labs.xyz` (stable now, set
  once, never changes), then restart backend. Check
  https://ghanti-dev.pi4labs.xyz/health — `dry_run:false`,
  `sarvam_missing:[]`, `env:dev`, `db:neon-postgres` means real
  calls can ring. Text test / master code need no call.
- Database is Neon only (SQLite dead), one branch for now:
  **production**. Local backend (`GHANTI_ENV=dev`) and VM
  (`GHANTI_ENV=prod`) both use the production branch pooled
  `DATABASE_URL`; GHANTI_ENV is only a label, so stranger signups
  via the tunnel land in production data, same as live.
- Anyone with the link can reach your local backend while the
  tunnel runs. Stop cloudflared (Ctrl+C) when the test ends; the
  hostname then returns a Cloudflare 1033 error until restarted.
- Old ngrok flow: docs/ngrok-local-test.md still works as backup.
