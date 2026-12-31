# Call Flow

## Happy path

```mermaid
sequenceDiagram
    participant A as Coding agent
    participant G as Ghanti
    participant S as Sarvam Voice Agents
    participant P as Owner phone
    A->>G: call_me(summary, question, context)
    G->>G: save call status=calling + trace
    G->>S: outbound call (summary, question, context, webhook)
    S->>P: ring, speak summary + question
    P-->>S: voice reply / command
    S->>G: POST /webhook/sarvam (status, transcript, user_response)
    G->>G: save result + trace transcript_saved
    A->>G: wait_for_result(call_id)
    G-->>A: status, user_response, transcript
```

The agent loop is: `call_me` once, then repeat
`wait_for_result(call_id)` (max 25s per wait) until it returns a
final status or a `pending_question`.

## Mid-call question (the differentiator)

If the owner asks something not in the summary/context, Sarvam's
voice agent calls its `ask_coding_agent` tool, which posts to
Ghanti `POST /api/ask`. Ghanti parks the question and holds the
request open up to 25s (Sarvam tool max wait is 30s).

```mermaid
sequenceDiagram
    participant P as Owner
    participant S as Sarvam agent
    participant G as Ghanti /api/ask
    participant A as Coding agent
    P->>S: "Which file failed?"
    S->>G: POST /api/ask {question}
    G->>G: pending_questions row + trace
    A->>G: wait_for_result returns pending_question
    A->>G: answer_question(answer, call_id)
    G-->>S: {answer}
    S->>P: speaks the answer, call continues
```

Safety details in `calls/ask.py`:

- Explicit `call_id` must be the currently active call, else the
  owner gets a polite "pass it on after the call" answer.
- No `call_id` + several owners calling at once: never guess.
  Parking one owner's question on another's call would leak data.
- Timeout (25s, no agent answer): same polite fallback, traced.
- `context` preloaded in `call_me` helps expected follow-ups but
  does not replace this loop for unexpected questions.

## Call states

```mermaid
stateDiagram-v2
    [*] --> calling: trigger saved
    calling --> dry_run: Sarvam not configured
    calling --> failed: Sarvam error before/at dial
    calling --> completed: webhook status
    calling --> no_answer: webhook status verbatim
    calling --> calling: webhook never arrives (stale after 300s)
    dry_run --> [*]
    failed --> [*]
    completed --> [*]
    no_answer --> [*]
```

Status from the Sarvam webhook is stored verbatim. The dashboard
maps `busy / no_answer / noanswer / unanswered / not_answered /
rejected` to a "No answer" badge; unknown values show as Failed.

## No-answer: current behaviour and known gap

Today, honestly:

- No-answer saves empty reply/transcript and shows in the log.
- **No retry, no SMS/WhatsApp fallback, no voicemail, no callback
  link.** The agent or user must trigger again.
- Known gap: `wait_for_result` treats only `completed`, `failed`,
  `dry_run`, or a non-empty `user_response` as final. A no-answer
  status is not final there, so an agent looping blindly can wait
  forever. `get_call_result` does return the raw status.
- If the webhook never arrives, the DB row stays `calling`; the
  dashboard shows Failed after 300s (display only) and new calls
  stop being blocked.

Fixing the terminal-status gap is the first good medium task in
[contributing](13-contributing.md). Retry/fallback policy is a
product decision, not yet approved; do not invent it.

## Text test (no phone, no cost)

`POST /api/simulate` runs the same pipeline with typed conversation
instead of Sarvam. Question-like turns fire the ask loop; other
turns become `user_response`. Trace is stored like a real call.
Use this for almost all development. Sample transcript:
`POST /api/sample-call` and `docs/sample-transcript.json`.
