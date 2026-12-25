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

## Progress (pending, in order)
- Import existing Blob waitlist members into SQLite, deploy to VM with ADMIN_EMAIL env
- Waitlist Google Sheet mirror: pushed, Apps Script + Vercel env pending
- Waitlist members API: pushed, WAITLIST_ADMIN_SECRET env pending
- Sarvam API tool ask_coding_agent config in Voice Agents dashboard
- Real call test + recording + Saaras transcript
- Dashboard lock / auth guard
- MCP test with real coding agent
- Mayura translate + Prism urgency in code
- Indian languages in voice agent
- Multiple devices, per-device conditions:
  - Each connection: name, own API key/webhook, own conditions, own phone
  - Call log shows which device rang
- Deploy latest to VM, commit/push on Alien say
- Demo video, posts, forms, checkpoint daily

