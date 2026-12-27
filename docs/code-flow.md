# Ghanti code flow

Files, functions, and objects passed around. Read top to bottom = one call.

```mermaid
flowchart TD
    subgraph MCP["mcp/server.py - coding agent side"]
        call_me["call_me(summary, question, context)"]
        wait["wait_for_result(call_id) loop"]
        answer_q["answer_question(answer, call_id)"]
    end
    subgraph APP["app.py + schemas.py"]
        schema["CallRequest object<br/>summary, question, context, agent_name"]
    end
    subgraph ROUTES["calls/routes.py - doors only"]
        create_route["POST /api/calls<br/>create_call(call_request)"]
        webhook_route["POST /webhook/sarvam<br/>sarvam_webhook(body)"]
        ask_route["POST /api/ask + /api/answer<br/>+ /api/simulate"]
    end
    subgraph LOGIC["calls/logic.py - brain"]
        trigger["trigger_call(call_request)"]
        call_obj["call object dict<br/>id, status, summary, question,<br/>context, user_response, transcript"]
        webhook_logic["handle_sarvam_webhook(body)<br/>body: transcript, user_response"]
    end
    subgraph SARVAM["calls/sarvam.py"]
        outbound["place_outbound_call(call, settings)<br/>settings: owner_name, owner_phone"]
        sarvam_api["Sarvam Instant Outbound API<br/>variables: summary, question, user_name"]
    end
    subgraph ASK["calls/ask.py - mid-call loop"]
        pending["pending_questions row per call<br/>call_id, id, question, answer, created_at"]
        simulate["simulate_conversation(simulate_request)<br/>conversation text in, trace + tool_calls out"]
    end
    subgraph DB["db.py - Neon Postgres production branch (dev + prod, one branch)"]
        save_call["save_call(call) upsert one row"]
        load_calls["load_calls() -> calls list"]
        tables["tables: calls, call_traces, pending_questions, users, waitlist, kv"]
        trace["add_trace(call_id, step, detail)<br/>load_trace(call_id) -> trace list"]
    end
    phone["Owner phone rings<br/>voice agent speaks, owner replies"]

    call_me -->|"JSON body"| schema
    schema --> create_route
    create_route --> trigger
    trigger --> call_obj
    call_obj --> save_call
    save_call --> tables
    trigger --> outbound
    outbound --> sarvam_api
    sarvam_api --> phone
    phone -->|"owner asks new question"| ask_route
    ask_route --> pending
    pending -->|"wait_for_result sees it"| wait
    wait --> answer_q
    answer_q -->|"answer text"| pending
    pending -->|"spoken on same call"| phone
    phone -->|"call ends"| webhook_route
    webhook_route --> webhook_logic
    webhook_logic -->|"update call_obj"| save_call
    wait -->|"GET /api/calls/id"| load_calls
    load_calls -->|"user_response + transcript"| call_me
    simulate --> pending
    simulate --> call_obj
```

## Objects passed around

- `CallRequest`: summary, question, context, agent_name. In from MCP/webhook/dashboard.
- `call` dict: id, created_at, status, summary, question, context, source, user_response, transcript, error. Saved in calls table.
- `settings`: owner_name, owner_phone_number. Saved in kv.
- `pending_question`: call_id, id, question, answer, created_at. One row per call in pending_questions table.
- One call/test at a time: ensure_no_active_call() rejects duplicate sample/simulate/call with 409 while a recent calling/pending/simulated record exists (stale expiry 300s/90s); dashboard disables Call me/Sample/Run text test with Running... state.
- `transcript`: list of {role, en_text}. JSON text in calls.transcript column.
- `user_response`: owner's final spoken reply, plain text.
- `trace`: list of {created_at, step, detail}, one row per real executed step in call_traces table, same format in text-test result and Calls -> View. Steps: trigger_received, call_record_saved, sarvam_outbound_request/response/error, webhook_received, transcript_saved, tool_call, pending_question, answer_question, tool_result, voice_agent/simulate_turn/user_response/done (text test). Settings calls_used counts actual placed project calls only and never blocks.

## Side flows

- Auth: auth/routes.py signup/login -> auth/logic.py JWT -> users table.
- Admin: admin/routes.py /api/me + /api/data/* -> db.py tables, non-admin gets 404.
- Waitlist: admin/routes.py POST /api/waitlist -> db.py waitlist table.
