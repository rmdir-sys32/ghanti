# Ghanti Features
Read bottom for pending. Only Completed / Progress.

## Completed
- Waitlist landing live, signup storage
- UI landing copy, dashboard, login pages
- FastAPI backend, simple MVC, SQLite
- Webhook trigger, MCP call_me
- Sarvam outbound call integration, 7-call limit
- Owner name/phone settings
- JWT login/signup, dashboard login redirect
- Sample transcript saved as call record
- Call log table, text status badges, View opens chat subpage (agent left red, user right)
- Conditions for one device: trigger + quiet hours + cooldown in SQLite, backend checks before call, emergency bypasses quiet hours
- MCP call_me context: coding agent preloads file snippet/diff/error, voice agent answers follow-ups from it
- Live mid-call question backend: /api/ask waits, MCP answer_question replies on same call
- MCP wait_for_result loop: coding agent handles pending_question, then final reply + transcript
- Waitlist table in SQLite + super admin console (hidden from normal users, logout)
- Permanent backend tests: tests/test_app.py, 7 passing

## Progress (pending, in order)
- DAY 2 MAJOR: voice agent testing without calls, use Sarvam Canvas test agent (Chat/Voice) + Tests tab simulated conversations + AI judge, cases in docs/voice-agent-tests.md. Do not build own simulator.
- Waitlist: import all 6 Blob rows (duplicates kept) + form saves both SQLite and Blob, code ready local, deploy/push pending
- Waitlist Google Sheet mirror: pushed, Apps Script + Vercel env pending
- Waitlist members API: pushed, WAITLIST_ADMIN_SECRET env pending
- Sarvam API tool ask_coding_agent config in Voice Agents dashboard
- Real call test + recording + Saaras transcript
- Dashboard lock / auth guard
- MCP test with real coding agent
- No Mayura/Prism: voice agent auto-translates, emergency (health tracker) must always call, no urgency decision
- Indian languages in voice agent
- Multiple devices, per-device conditions:
  - Each connection: name, own API key/webhook, own conditions, own phone
  - Call log shows which device rang
- Deploy latest to VM, commit/push on Alien say
- Demo video, posts, forms, checkpoint daily

