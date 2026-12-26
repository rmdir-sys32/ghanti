"""Sarvam caller: ask Sarvam Voice Agents to phone the owner.

This is the only file that talks to Sarvam's outbound-call API. It sends
the agent name, summary, context and question as variables for the voice
agent to speak, plus a webhook URL so Sarvam can post the result back
(see sarvam_result in calls/logic.py). Until the Sarvam env vars are set it
runs in dry-run mode and places no real call.
"""

import httpx

import config


def _sarvam_is_configured():
    """True only when every Sarvam env var needed for a real call is set."""
    return bool(
        config.SARVAM_API_KEY
        and config.SARVAM_ORG_ID
        and config.SARVAM_WORKSPACE_ID
        and config.SARVAM_APP_ID
        and config.SARVAM_CONNECTION_ID
        and config.AGENT_PHONE_NUMBER
        # Sarvam rejects a localhost webhook URL with 422; only a public
        # https base URL can receive the call-result webhook.
        and config.PUBLIC_BASE_URL.startswith("https://")
    )


async def place_sarvam_call(call: dict, owner_name: str) -> dict:
    """Trigger Sarvam Voice Agents Instant Outbound API for one call."""
    if not _sarvam_is_configured():
        # Dry run: pretend the call was placed so the rest of the flow
        # (saving the record, dashboard, polling) can be tested for free.
        return {"dry_run": True, "attempt_id": f"dry-{call['id']}"}
    outbound_url = (
        "https://apps.sarvam.ai/api/outbounds/v1/orgs/"
        f"{config.SARVAM_ORG_ID}/workspaces/{config.SARVAM_WORKSPACE_ID}/outbounds"
    )
    # The context rides along inside the summary, marked "do not read
    # aloud", so the voice agent can answer follow-up questions from it
    # without speaking the whole background to the owner.
    summary_with_context = call["summary"] + (
        (
            "\nBackground context, do not read aloud unless asked. Answer follow-up questions only from this, else say you do not know:\n"
            + call["context"]
        )
        if call.get("context")
        else ""
    )
    payload = {
        "app_config": {
            "app_id": config.SARVAM_APP_ID,
            "app_version": config.SARVAM_APP_VERSION,
            "connection_config": {
                "connection_id": config.SARVAM_CONNECTION_ID,
                "agent_phone_number": config.AGENT_PHONE_NUMBER,
            },
            "agent_variables": {
                "user_name": owner_name or config.OWNER_NAME,
                "agent_name": call["agent_name"],
                "summary": summary_with_context,
                # No "context" variable: the agent only defines user_name,
                # agent_name, summary, question; context rides in summary.
                "question": call["question"],
            },
        },
        "user_config": {"user_phone_number": call["phone_number"]},
        "webhook_config": {
            "url": f"{config.PUBLIC_BASE_URL}/webhook/sarvam",
            # Our call id comes back with the webhook, so we can match the
            # result to the saved call record.
            "metadata": {"ghanti_call_id": call["id"]},
        },
    }
    async with httpx.AsyncClient(timeout=30) as http_client:
        response = await http_client.post(
            outbound_url, json=payload, headers={"X-API-Key": config.SARVAM_API_KEY}
        )
        if response.status_code >= 400:
            # Keep Sarvam's validation detail; raise_for_status alone
            # hid the exact 422 reason from the trace.
            raise RuntimeError(
                f"Sarvam outbound {response.status_code}: {response.text[:1000]}"
            )
        return response.json()
