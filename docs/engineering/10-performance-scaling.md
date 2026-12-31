# Performance and Scaling

Honest current state first. Ghanti is small; the bottlenecks are
known and mostly deliberate tradeoffs.

## Latency budget (one call)

| Stage | Budget / behaviour |
| --- | --- |
| Trigger API | Save record + trace, then Sarvam outbound request; returns record, does not wait for call end |
| Ring + conversation | Sarvam/telephony bound, outside Ghanti control |
| Mid-call answer | `POST /api/ask` held up to 25s; Sarvam tool max wait 30s; agent poll is 1s in `wait_for_result`, 0.5s server-side in ask loop |
| Result webhook | One save + trace rows; dashboard reads on refresh, no polling |
| UI actions | Loaders with timeouts: login/signup 15s, normal API 30s, verification/call 60s, text test 45s, health 15s |

## Known bottlenecks

1. **One worker.** Pending phone OTP lives in process memory.
   Multiple workers would split OTP state. Fix: move pending OTP
   to DB/Redis with expiry, then scale workers.
2. **One active call per owner** (`409` guard). Deliberate for
   correctness of the ask loop. Parallel calls per owner need
   per-call pending routing proof first (partially there).
3. **Per-request DB lookups** for API keys and identity. Fine now;
   measure before caching, revocation must stay immediate.
4. **Call list loads traces.** `GET /api/calls` returns trace data;
   long histories will get heavy. Fix path: pagination +
   trace-on-detail only.
5. **Neon connection churn.** Settings snapshot uses one
   connection; other paths open per operation. Add pooling
   (Neon pooled URL / pooler) before load testing.
6. **Shared dev/prod Neon branch.** A local heavy query hits prod.
   Separate branches before growth.

## What was already fixed (do not regress)

- Dashboard polling every 5s removed; load once + refresh on action.
- Migrations once at startup under advisory lock, not per request.
- Settings: one connection, 3 queries, real `COUNT` of placed calls.
- Single-flight + short cache for settings/API-key lists in UI.

## Scaling path, in order

1. Separate Neon dev/prod branches; pooled connections.
2. Pending OTP + pending questions fully DB-backed (questions
   already are); run 2+ workers behind the same origin.
3. Paginate call log; lazy-load traces.
4. Terminal no-answer handling + retry/fallback policy decision.
5. Rate limits/credits only as an explicit product decision with
   numbers approved by the owner. None exist today except failed
   verification confirms.
6. Queue outbound triggers if Sarvam latency ever blocks API
   threads under load; keep save-before-dial invariant.

## Measuring

- `/health` build marker proves deployed code version.
- Traces give per-step timestamps for real calls; use them before
  guessing. Quote real numbers, never invented benchmarks.
- Load test against a throwaway DB and dry-run mode. Never load
  test with real calls or production data.
