# Deployment and Ops

Push/deploy only when the owner explicitly says so for that change.
Local first, owner reviews, then push with a proper commit message.

## Surfaces

| Surface | Serves | Deploy route |
| --- | --- | --- |
| `https://ghanti.pi4labs.xyz` | Landing, dashboard, API, `/mcp` | Oracle VM, systemd service, HTTPS via Cloudflare DNS |
| `https://tryghanti.vercel.app` | Waitlist page only | Vercel project, root `waitlist/`, Git-linked to main |
| `https://ghanti-dev.pi4labs.xyz` | Local PC backend via Cloudflare Tunnel | Developer machine; only while backend + tunnel run |
| GitHub `rmdir-sys32/ghanti` | Source of truth after push | Main branch |

Do not touch Ghanti DNS records when changing other subdomains.

## Deploy checklist (backend/VM)

1. Confirm PC copy = intended commit; review diff, secret scan.
2. Back up VM app folder (tarball) before replacing files.
3. Preserve VM `.env` and binary assets not in Git (e.g. `og.png`).
4. Restart service for backend changes; static/docs-only may not
   need restart, but verify served files either way.
5. Verify: `/health` (build marker, `env: prod`, `db:
   neon-postgres`, `dry_run: false`, `sarvam_missing: []`),
   landing, dashboard load, `/mcp` unauthenticated = `401`,
   waitlist page if touched.
6. Tell the owner the exact URL + hard-refresh step. A ready
   deployment record is not proof; fetch the live page.

## Deploy checklist (waitlist/Vercel)

1. Changes in `waitlist/` only; do not touch it for main-site work.
2. Confirm Vercel production branch and commit on the deployment.
3. Fetch `tryghanti.vercel.app`; confirm waitlist form intact and
   no signup/live claims. Auto-deploy from push can overwrite
   manual deploys, so assets must live in the repo.

## Environment ops

- VM `.env` is the production config; PC `.env` is local. Names in
  [onboarding](01-onboarding.md). Values never in chat/docs/Git.
- `PUBLIC_BASE_URL` must match the surface: prod domain on VM,
  tunnel domain locally. Wrong value breaks Sarvam callbacks and
  reset links with confusing errors.
- SMTP unset = forgot-password email silently not sent. Setting
  `SMTP_*` + restart enables it; test with owner approval.
- Rotating `JWT_SECRET` invalidates all login sessions.

## Rollback

- VM: restore the pre-deploy tarball, restart, verify `/health`
  build marker returns to previous value.
- Vercel: promote the previous production deployment, then fix
  main so the next auto-deploy does not re-break it.
- DB: migrations are additive; rollback code first, schema
  cleanup later with owner approval. No destructive down-migrations
  against the shared branch.

## Troubleshooting

| Symptom | Likely cause | Check |
| --- | --- | --- |
| Old UI after deploy | Browser cache or stale JS version | Hard refresh; compare served file vs repo; bump cache-bust |
| `dry_run: true` | Sarvam env missing | `/health` `sarvam_missing` names |
| Sarvam 401 on call | Wrong key type (core vs Voice Agents) | `/health` `sarvam_key_is_voice_agents` |
| Verification 503 | Missing Sarvam config or localhost `PUBLIC_BASE_URL` | Health + tunnel doc |
| Button does nothing | Stale JS, inline script error, tour overlay | Browser console + loaded script version |
| API keys 404 | Stale backend process | Restart backend, check build marker |
| Call stuck `calling` | Webhook never arrived | Trace rows; stale after 300s, new calls unblock |
| Agent waits forever | No-answer not terminal in `wait_for_result` | `get_call_result` status; known gap |
| Reset email never arrives | SMTP not configured | `SMTP_*` env on VM |
| Everyone sees same calls | Owner filter missing (security bug) | Stop, fix isolation, add second-account test |
