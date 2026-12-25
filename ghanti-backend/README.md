# Ghanti Backend

FastAPI backend + Python MCP server. Webhook/MCP in, Sarvam Voice Agents
instant outbound call out, spoken reply back via Sarvam's result webhook.

## Run
```bash
pip install -r requirements.txt
cp .env.example .env   # fill Sarvam keys + your phone number
uvicorn app:app --reload --port 8000
```
Open http://localhost:8000 for the dashboard (ghanti-ui).
Without Sarvam keys it runs in dry-run mode: calls are recorded, no phone rings.

## Trigger a call (webhook)
```bash
curl -X POST localhost:8000/webhook/trigger -H 'Content-Type: application/json' \
  -d '{"summary":"Build finished","question":"Approve deploy?"}'
```

## MCP (coding agents)
```bash
python mcp/server.py
```
Tools: `call_me(summary, question)`, `get_call_result(call_id)`.
