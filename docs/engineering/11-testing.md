# Testing

Permanent tests live in `ghanti-backend/tests/` (24 files, ~140
test functions). Every behaviour change needs a test in the same
change. No fake evidence: traces, counts, and transcripts in
tests must exercise real code paths with mocked provider only.

## Run tests

Tests need PostgreSQL. `conftest.py` uses an ephemeral Postgres
where available, or `TEST_DATABASE_URL` pointing at a dedicated
test database. **Test setup drops tables. Never point it at
production.**

```bash
cd ghanti-backend
python -m pip install -r requirements-test.txt
python -m pytest tests/test_public_copy.py -q
```

Run each test file in a fresh process when running many files;
shared state between files has caused false failures. Node is
needed for a few JS checks; on Windows, PostgreSQL `bin` must be
on PATH for ephemeral instances. See root README "Run tests" for
the current exact instructions.

## What suites cover

| Area | Files |
| --- | --- |
| Core app/calls | `test_app.py`, `test_active_operations.py`, `test_client_labels.py` |
| API keys | `test_api_keys.py` (issue, hash-only storage, revoke = 401 everywhere) |
| Phone verification | `test_phone_verification.py`, `test_phone_columns.py`, `test_phone_policy.py` |
| OAuth | `test_oauth.py` (discovery, DCR, PKCE, token, revoke) |
| MCP | `test_mcp.py`, `test_mcp_clients.py` (tools, isolation, client snippets) |
| DB/migrations | `test_db_migrations.py`, `test_settings_dedupe.py` |
| Auth/reset/traces | `test_forgot_and_traces.py`, `test_trace_ui.py` |
| UI regressions | `test_dashboard_regressions.py`, `test_boot_flash.py`, `test_submit_buttons.py`, `test_ui_loaders.py`, `test_connect_markup.py`, `test_dashboard_signup_mobile.py`, `test_mobile_stickers.py`, `test_share_preview.py`, `test_ui_encoding.py` |
| Public copy guard | `test_public_copy.py` (product framing, no stale claims) |

## Known test debt

- Full suite has stale failures from earlier UI/rule changes
  (last full run: 107 passed, 21 failed; stale UI assertions and
  old tests reusing one phone number against newer phone rules).
  Focused suites for changed areas pass. Do not claim "all green"
  without a fresh full run; fixing stale tests is a good task.
- Authenticated end-to-end call loop (real phone, transcript,
  mid-call answer) is not covered by automated tests and needs
  owner-approved manual verification. Never place real calls in CI.

## Adding tests

1. Name: `test_<area>.py`, functions `test_<behaviour>`.
2. Cover the stranger path: new account, second account isolation,
   revoked key, unverified destination, duplicate active call.
3. Mock Sarvam at `place_sarvam_call`; assert trace rows saved.
4. UI text changes: extend `test_public_copy.py` guard style.
5. Run the nearest suite + `test_public_copy.py` before handover;
   report exactly what ran.
