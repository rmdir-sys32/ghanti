# Mid-call question flow

Coding agent is the brain. Voice agent is mouth + ears.

```mermaid
flowchart TD
    A[Coding agent finishes / stuck / needs decision] --> B[call_me summary, question, context]
    B --> C[Ghanti backend checks conditions]
    C --> D[Sarvam voice agent calls owner]
    D --> E[Owner hears summary, replies]
    E --> F{Owner asks something new?}
    F -- No --> G[Call ends]
    F -- Yes --> H[Voice agent: let me check]
    H --> I[API tool ask_coding_agent POST /api/ask, waits 25s]
    I --> J[Backend saves pending_question]
    J --> K[Coding agent wait_for_result returns pending_question]
    K --> L[Coding agent reads file / checks / decides]
    L --> M[answer_question answer]
    M --> N[Backend returns answer to Sarvam tool]
    N --> O[Voice agent speaks answer, same call]
    O --> E
    G --> P[Sarvam webhook: transcript + user_response]
    P --> Q[wait_for_result returns final reply + transcript]
    Q --> R[Coding agent continues work]
```

## Try locally, no real call
Restart backend, then two terminals:

Terminal 1 (waits):
`curl.exe -X POST http://localhost:8000/api/ask -H "Content-Type: application/json" -d "{\"question\":\"What is in app.py?\"}"`

Terminal 2 (within 25 seconds):
`curl.exe -X POST http://localhost:8000/api/answer -H "Content-Type: application/json" -d "{\"answer\":\"It has the FastAPI routes.\"}"`

Terminal 1 returns the answer.

## Try real call
1. Deploy latest backend to VM (ghanti.pi4labs.xyz). Sarvam cannot reach localhost.
2. Sarvam dashboard: API tool `ask_coding_agent`, During conversation, POST https://ghanti.pi4labs.xyz/api/ask, body transcript = Call Transcript variable, response template {{answer}}, max wait 30s.
3. Agent instruction: if owner asks anything not in summary/context, say let me check, call tool:ask_coding_agent, speak the answer.
4. Install Ghanti MCP in coding agent with GHANTI_URL=https://ghanti.pi4labs.xyz.
5. Tell coding agent: call me with summary, then loop wait_for_result, answer pending_question, continue.
6. On call, ask something not in summary, e.g. what is written in a file.
