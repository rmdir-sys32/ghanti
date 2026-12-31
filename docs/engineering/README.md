# Ghanti Engineering Docs

For interns and new joiners. Ghanti is a voice-calling layer for
anything that needs a human: a coding agent, webhook, or device asks
Ghanti to ring the owner, speaks a summary and question, takes a voice
reply (including mid-call questions answered by the agent), and saves
the result.

Voice stack: Sarvam Voice Agents, with Bulbul (speech), Saaras
(transcription), and Sarvam's 1.05B conversation model.

## Reading order

1. [Onboarding](01-onboarding.md) — run it locally in your first hour.
2. [HLD](02-hld.md) — system shape, components, deployment.
3. [Call flow](04-call-flow.md) — the one flow that matters, end to end.
4. [LLD: backend](03-lld-backend.md) — modules and request lifecycle.
5. [Data model](05-data-model.md) — 13 Postgres tables, isolation.
6. [Auth and security](06-auth-security.md) — JWT, API keys, OAuth, OTP.
7. [API, MCP, webhook](08-api-mcp-webhook.md) — contracts and examples.
8. [Frontend](07-frontend.md) — plain HTML/CSS/JS dashboard.
9. [Design decisions](09-design-decisions.md) — why it is built this way.
10. [Performance and scaling](10-performance-scaling.md) — limits today.
11. [Testing](11-testing.md) — run and add tests.
12. [Deployment and ops](12-deployment-ops.md) — VM, Vercel, tunnel.
13. [Contributing](13-contributing.md) — workflow and first tasks.
14. [Glossary and FAQ](14-glossary-faq.md)

## Existing docs (do not duplicate these)

- [../context.md](../context.md) — product state and next steps.
- [../features.md](../features.md) — Completed / Progress lists.
- [../progress.md](../progress.md) — dated change log, newest at bottom.
- [../code-flow.md](../code-flow.md) — file/function/object map.
- [../mid-call-flow.md](../mid-call-flow.md) — mid-call ask/answer notes.
- [../tunnel-local-test.md](../tunnel-local-test.md) — public tunnel for local testing.
- [../../AGENTS.md](../../AGENTS.md) — repo rules for humans and agents.
- [../../README.md](../../README.md) — user-facing setup and client configs.

## Ground rules before you touch code

- Read `AGENTS.md` first. It is binding, not decoration.
- Smallest working change. Exact task only. No drive-by redesign.
- Never place a real call unless the owner explicitly asks. Use the
  text test (`POST /api/simulate`) or sample transcript instead.
- Secrets live only in `.env`. Never commit or paste them.
- Every change updates `docs/progress.md` and `docs/features.md`.
