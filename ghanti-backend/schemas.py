"""Request shapes: what JSON each endpoint expects.

FastAPI checks incoming JSON against these classes before the route
runs, so a missing or wrong-typed field is rejected automatically.
Field names here are part of the public API: do not rename them.
"""

from pydantic import BaseModel


class SettingsRequest(BaseModel):
    """Owner settings saved from the dashboard: who Ghanti should call."""

    owner_name: str
    owner_phone_number: str


class CallRequest(BaseModel):
    """Ask Ghanti to ring the owner and speak a summary.

    This is the main request of the whole product. It comes from a
    webhook, the MCP tools, or the dashboard UI.
    """

    summary: str  # spoken to the owner, keep it short
    question: str = ""  # the decision Ghanti asks the owner, if any
    agent_name: str = "coding agent"  # who is asking, spoken in the call
    source: str = "webhook"  # webhook | mcp | ui
    phone_number: str = ""  # empty = verified owner number only
    context: str = ""  # file snippet/diff/error, voice agent answers from this



class AuthRequest(BaseModel):
    """Name + email + password for signup; name ignored on login."""

    email: str
    password: str
    name: str = ""


class WaitlistRequest(BaseModel):
    """Email joining the public waitlist from the landing page."""

    email: str


class ForgotPasswordRequest(BaseModel):
    """Email asking for a password reset link."""

    email: str


class ResetPasswordRequest(BaseModel):
    """One-use reset token from the emailed link + new password."""

    token: str
    password: str
