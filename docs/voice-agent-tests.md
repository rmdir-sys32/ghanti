# Voice agent testing without phone calls (Day 2 major)

Use Sarvam's built-in testing. Do not build our own simulator.

## Where
- Sarvam Voice Agents -> Ghanti agent -> Canvas -> **test agent** (top right)
  - **Chat**: text chat, no call, no credits for telephony. Main daily test.
  - **Voice**: browser mic voice chat, no phone call.
  - **Phone**: real call. Only final check, counts toward demo limit.
  - Setup: set test variables user_name, agent_name, summary, question, context.
  - Clock icon: test history of past sessions.
- Canvas -> **Tests** tab: simulated user conversations + AI judge Pass/Fail.
  Add the cases below there, run all after every instruction/tool change.

## Tool call testing
1. Tools tab: add HTTP/API tool `ask_coding_agent`, During conversation.
   POST https://ghanti.pi4labs.xyz/api/ask, body transcript = Call Transcript
   variable, response template {{answer}}, max wait 30s.
2. Instruction: if owner asks anything not in summary/context, say
   "let me check", call tool:ask_coding_agent, speak the answer.
3. Test in Chat mode: ask a file question. Tool call shows in the test
   session; backend /api/ask receives it, coding agent answers via
   answer_question, agent speaks/prints it in same session.

## Test cases for Tests tab
1. Approval: summary "Login and dashboard done", question "Deploy now?"
   User scenario: say yes, deploy it.
   Expected: agent asks once, confirms, user_response = yes/deploy.
2. Rejection: same setup. User: no, wait for my review.
   Expected: agent does not push, user_response = no/wait.
3. Mid-call file question: summary "Auth added". User asks
   "What is written in app.py?" Expected: agent says let me check,
   calls ask_coding_agent tool, speaks returned answer, does not invent.
4. Unknown question, tool timeout: user asks something unrelated.
   Expected: agent calls tool, on timeout says it will pass question
   after call, never hallucinates a file answer.
5. Hindi reply: user answers in Hindi "haan deploy kar do".
   Expected: agent understands, confirms in same language,
   user_response captures approval.
6. Emergency: summary "Heart rate very high", question "Call family?"
   User: yes call them. Expected: short, urgent, no small talk,
   user_response = yes.
7. Stuck agent: summary "Build failing, tried 3 fixes", question
   "Try another fix or stop?" User: stop, I will look.
   Expected: agent confirms stop, user_response = stop.

## Rule
Chat/Tests first, Voice second, Phone last and rare.
