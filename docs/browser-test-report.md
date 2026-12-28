# Ghanti browser test report

Tested 2026-12-27 using Playwright against an isolated local copy, with a temporary PostgreSQL instance and Sarvam credentials absent. No production data or real calls were used.

## Results

| Flow | Result | Evidence |
|---|---|---|
| Landing and signup | Pass | Landing rendered, account created, dashboard opened. |
| Fresh dashboard | Fail | After signup the dashboard remained on the loading skeleton. Body retained the booting class after settings returned 200. Navigation and form were hidden. |
| Phone verification | Partial | Missing challenge returned 400. With Sarvam disabled the call request returned 503 and the phone remained unsaved. Real delivery was not tested. |
| Dashboard navigation | Diagnostic pass | Removing the booting class in the browser and marking the test account verified in the isolated database allowed navigation. This required intervention. |
| API keys | Pass after diagnostic setup | Generated a key, saw it once, confirmed the row, deleted it and saw revoked status. |
| Connect | Pass | Client tabs and Codex configuration displayed. External client connection was not exercised. |
| Text test | Pass | Submitted a coding agent answer. The trace and captured reply appeared in the UI. |
| Sample and history | Pass | Sample appeared in the log. View displayed conversation and trace. Delete confirmation worked. |
| Mobile | Partial | At a 390 x 844 browser setting the navigation toggle and Connect tabs worked. API keys had horizontal overflow (document scroll width 392 with inner width 355). Connect showed no horizontal overflow in the measured view. |

## Follow-up

1. Clear the booting state after dashboard initialization succeeds or fails. Recheck fresh signup and reload without browser intervention.
2. Make the API key table scroll inside its container on narrow screens.
3. Retest voice OTP and live calls on a configured Sarvam backend with an authorized phone. The isolated run could not verify delivery or real billing.
4. Check login, logout, account isolation, OAuth authorization and external MCP clients in a follow-up browser or integration run. These were outside the completed browser paths.

The isolated account and test key were created only in the temporary database. The key was revoked. Browser diagnostic changes were temporary.

## Follow-up verification

A 390px browser preview with an isolated PostgreSQL database showed phone setup for a new unverified account and labeled API key rows without horizontal scrolling. The signup redirect and expired-session handling have regression checks. No real verification call was placed.
