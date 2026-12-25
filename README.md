# Ghanti

Your coding agent rings you when it's done.

Ghanti is a voice-calling layer for anything that needs a human. Connect a system via MCP or a webhook URL, set the condition, and Ghanti schedules a real phone call with a spoken summary. You reply by voice, and your answer goes back.

- `waitlist/` — landing page, live at https://tryghanti.vercel.app
- `ghanti-core/` — the calling engine (MCP + webhook)

Built for the Sarvam AI Year-End Hackathon (Dec 25-30, 2026) with Sarvam Voice Agents, Bulbul, Saaras, and Sarvam 105B.

## Setup

Waitlist site: deploy the `waitlist/` folder on Vercel. It needs a Vercel Blob store; the `BLOB_READ_WRITE_TOKEN` env var is added automatically when you link one.

Core: set `SARVAM_API_KEY` in your environment, then run the TypeScript entry in `ghanti-core/src/`.
