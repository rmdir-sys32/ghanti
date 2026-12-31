# Glossary and FAQ

## Glossary

| Term | Meaning |
| --- | --- |
| Owner | The person Ghanti rings; account holder with verified phone |
| Agent | Coding agent (Claude Code, Codex, Cursor, ChatGPT) or any system triggering a call |
| Summary | Short spoken update the voice agent says first |
| Question | Decision Ghanti asks the owner on the call |
| Context | Preloaded snippet/diff/error the voice agent can answer from |
| Pending question | Owner's mid-call question parked for the coding agent |
| Trace | Ordered DB rows of every real step in a call/test |
| Dry run | Sarvam not configured; flow recorded, no phone rings |
| Text test / simulate | Typed conversation through the same pipeline, no call |
| Personal key | `gh_...` API key tied to one user; hashed in DB, revocable |
| Attempt id | Sarvam's id for a placed call attempt |
| Waitlist site | `tryghanti.vercel.app`, waitlist only; main site is live |
| Console | Hidden super-admin table viewer |
| MCP | Model Context Protocol; Ghanti tools at `/mcp` |

## FAQ

**Does Ghanti decide when to call?**
No. The owner tells their agent/device to call; Ghanti rings.
No events, quiet hours, or conditions block a requested call.

**Which numbers can it call?**
Only the owner's verified Indian (+91) mobile. Override numbers
are rejected. International support is not built.

**What if the owner does not answer?**
Status is saved and shown as No answer. No retry or fallback
exists yet, and `wait_for_result` does not treat no-answer as
final (known gap). See [call flow](04-call-flow.md).

**Are there rate limits or credits?**
Only 10 failed verification confirms per hour per account.
No general API/call limit, no credits system.

**Which Sarvam products are used?**
Voice Agents, Bulbul (speech), Saaras (transcription), and the
1.05B conversation model. Do not claim other products or
languages unless verified in the live agent configuration.

**Why is forgot-password email not arriving?**
Flow exists, SMTP is not configured in production. Set `SMTP_*`
env vars and restart to enable.

**Can I test without spending call credits?**
Yes: dry-run mode, text test (`/api/simulate`), sample transcript.
Real calls only on explicit owner request.

**Local vs prod data?**
One Neon branch serves both today. Treat local work as touching
real data; tests must use a separate database.

**Where do I start contributing?**
[Onboarding](01-onboarding.md), then an easy task in
[contributing](13-contributing.md).
