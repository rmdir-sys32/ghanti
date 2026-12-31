# Contributing

## Workflow

1. Read `AGENTS.md`, `docs/context.md`, `docs/features.md`, bottom
   of `docs/progress.md`. Then read the exact files you will edit.
2. One task at a time, exact scope. No extra features, no redesign,
   no adjacent cleanup without owner approval.
3. Edit the authoritative copy first (owner PC folder), preserve
   uncommitted/other-agent work, surgical diffs only.
4. Test locally: nearest suite + public-copy guard. Walk the
   stranger path for user-facing changes (new account, second
   account isolation, click every changed button).
5. Update `docs/progress.md` (one dated line, newest at bottom)
   and `docs/features.md` (Completed/Progress) in the same change.
6. Hand over with proof: copy/branch/commit, exact address opened,
   account type, click path, observed result, untested items.
7. Push/deploy only when the owner explicitly says so. Proper
   commit name + description.

## Code style

- Readable first: comment each function/flow, docstrings, proper
  names, DRY, KISS. The owner must be able to follow the code.
- Smallest working change. Bare minimum that works beats clever.
- No shortcuts or fake evidence: real traces, real tables, full
  untruncated data, no silent caps.
- Owner-scope every query. Mask phones, hash secrets, never log
  credentials.
- Frontend: plain HTML/CSS/JS, current design, loaders on async
  buttons, no polling, cache-bust changed assets.
- State cost before spending call credits or money. Never place a
  real call without explicit owner request; text test by default.

## First good tasks

Easy (docs/UI/tests, low risk):

- Fix stale tests from the known-failure list; one file at a time.
- Add public-copy guard assertions for new landing claims.
- Mobile-width check: stickers/text overlap on landing + waitlist.
- Improve an error message to say the next action; add its test.

Medium (backend, needs isolation tests):

- Make no-answer/busy/rejected terminal in `wait_for_result`
  (remote + local MCP) with an overall deadline; permanent tests.
- Paginate call log; lazy-load trace on detail view.
- Move pending OTP from memory to DB with expiry (unlocks
  multi-worker); keep 5-try/5-minute semantics.
- Callback URL for webhook systems: POST result after call ends,
  signed, owner-scoped, retry policy approved by owner first.

Ask first (product/security decisions):

- Rate limits, credits, pricing, retry/fallback policy.
- International numbers, new Sarvam languages, public launch.
- Schema changes on the shared Neon branch, deleting legacy code.

## PR / handover checklist

- [ ] Diff reviewed: every line traces to the task
- [ ] Tests added/updated and run; exact suites named
- [ ] Second-account isolation checked if data touched
- [ ] No secrets, phone numbers, or stale framing in copy
- [ ] Progress + features docs updated
- [ ] Exact local/live address verified, hard-refresh note given
- [ ] Untested items stated plainly
