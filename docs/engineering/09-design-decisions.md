# Design Decisions

Short ADRs. Format: decision, why, tradeoff, revisit when.

## ADR-1: No event/condition system; a request always rings

Permission lives in the owner's instruction to their agent
("call me after you are done"). No emergency flag, quiet hours,
cooldown, or trigger matching. Why: the agent only calls when
told; conditions added complexity and blocked wanted calls.
Tradeoff: a misbehaving agent can ring often; mitigated by
verified destination + revocable keys. Revisit if abuse appears;
then add per-user limits as a product decision, not silently.

## ADR-2: FastAPI monolith, feature folders

One Python process serves API, MCP, OAuth, and UI. Folders are
jobs (`calls/`, `auth/`, `admin/`). Why: smallest deployable unit,
readable by the owner, no build pipeline. Tradeoff: scaling is
vertical/single-worker today (OTP in memory). Revisit when
concurrent calls or workers are actually needed.

## ADR-3: Neon Postgres only, one branch for now

SQLite removed completely; `DATABASE_URL` required. Local and
prod share one Neon branch today. Why: shared real data while
building, zero sync bugs. Tradeoff: local mistakes can touch prod
data; tests must use a separate DB. Revisit before public
onboarding: dedicated dev branch + migration discipline.

## ADR-4: Plain HTML/CSS/JS frontend

No framework, no bundler. Why: dashboard is small, pages load
fast, any contributor can read it, backend serves it same-origin.
Tradeoff: large `dashboard.html/css`, manual state discipline.
Revisit if the dashboard grows real app complexity.

## ADR-5: MCP first, webhook second, mid-call via held request

Coding agents speak MCP; everything else can POST a webhook.
Mid-call questions hold `POST /api/ask` open up to 25s while the
agent answers through `wait_for_result`/`answer_question`.
Why: works with today's Sarvam tool wait (30s) and agent loop,
no extra infra. Tradeoff: long-held request, agent must stay in
the wait loop. Revisit with callback URL / push channel when
devices without agents need answers after the call.

## ADR-6: Verified phone is the only destination

Calls only to the owner's voice-OTP-verified Indian mobile.
Why: prevents spam/abuse and wrong-number leaks; identity of the
destination is the safety model. Tradeoff: India-only today,
onboarding friction. Revisit for international numbers with
equivalent verification and cost controls.

## ADR-7: Real traces in DB, temporary open traces

Every call/test step appends a trace row as it runs; dashboard
shows it. Traces are open to all signed-in accounts (own calls
only) with a removal warning. Why: debuggability and trust; no
fake evidence. Tradeoff: trace detail contains summary/context,
so owner-scoping is critical. Revisit: restrict or redact traces
before wider public use.

## ADR-8: Hashed keys checked per request, no cache

Revocation is immediate. Why: a leaked key must die instantly.
Tradeoff: one DB lookup per request. Fine at current scale;
revisit with short-TTL cache only if load proves it matters,
and keep revocation semantics explicit.

## ADR-9: Waitlist site separate from live product

`tryghanti.vercel.app` keeps a waitlist page while the main site
offers signup. Why: controlled public exposure. Tradeoff: two
landing copies to keep in sync for copy/FAQ. Revisit when the
product opens fully; then retire or redirect the waitlist.

## ADR-10: Cheapest/free route, existing platforms first

Prefer Sarvam/existing tools over building equivalents; state
cost before spending credits. Why: solo-builder economics.
Tradeoff: provider limits shape features (tool wait, languages).
Revisit per feature with real usage numbers.
