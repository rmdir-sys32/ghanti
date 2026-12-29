"""Forgot password: expiring single-use reset tokens, sent by email.

Flow:
1. POST /api/forgot-password {email} always answers with the same
   generic message, whether or not the account exists and whether
   or not email is configured (no account enumeration). When the
   account exists, a random token is generated, only its SHA-256
   hash is stored (password_reset_tokens, expiry + single use), and
   the reset link is emailed over SMTP when SMTP_* is configured.
   Without SMTP no mail leaves the server; the owner sets SMTP_*
   in .env to turn sending on (GHANTI_PASSWORD_RESET_DEV_LOG=1 logs
   the link server-side for local testing only).
2. POST /api/reset-password {token, password} spends the token
   atomically (db.consume_password_reset_token), stores a SHA-256
   hash (same as login) of the new password, and revokes existing sessions: JWT
   token_version is bumped and OAuth tokens are revoked. Personal
   API keys keep working (delete them in the dashboard if needed).
"""

import hashlib
import logging
import secrets
import smtplib
import time
from email.message import EmailMessage

import config
import db as store
from auth.logic import hash_password
from fastapi import HTTPException

log = logging.getLogger(__name__)

GENERIC_MESSAGE = (
    "If an account exists for that email, a password reset link "
    "has been sent. It expires in "
    f"{config.PASSWORD_RESET_TTL_MINUTES} minutes."
)


def _send_reset_email(email, reset_link):
    """Email the reset link over SMTP. False when SMTP is unset.

    Failures are logged (category only, never the link/token) and
    swallowed: the API response must stay generic either way.
    """
    if not config.SMTP_HOST or not (config.SMTP_FROM or config.SMTP_USERNAME):
        return False
    message = EmailMessage()
    message["Subject"] = "Reset your Ghanti password"
    message["From"] = config.SMTP_FROM or config.SMTP_USERNAME
    message["To"] = email
    message.set_content(
        "Someone asked to reset the password for this Ghanti account.\n\n"
        f"Reset it here (link expires in {config.PASSWORD_RESET_TTL_MINUTES} "
        f"minutes and works once):\n{reset_link}\n\n"
        "If this was not you, ignore this email; your password is unchanged."
    )
    try:
        with smtplib.SMTP(config.SMTP_HOST, config.SMTP_PORT, timeout=15) as smtp:
            if config.SMTP_USE_TLS:
                smtp.starttls()
            if config.SMTP_USERNAME:
                smtp.login(config.SMTP_USERNAME, config.SMTP_PASSWORD)
            smtp.send_message(message)
        return True
    except Exception as error:
        log.warning("password reset email failed for %s: %s",
                    email, type(error).__name__)
        return False


def forgot_password(email):
    """Start a reset if the account exists; always answer generically."""
    email = str(email or "").strip().lower()
    if email and store.get_user(email):
        token = secrets.token_urlsafe(32)
        store.create_password_reset_token(
            email,
            hashlib.sha256(token.encode()).hexdigest(),
            int(time.time()) + config.PASSWORD_RESET_TTL_MINUTES * 60,
        )
        reset_link = (
            f"{config.PUBLIC_BASE_URL}/ui/reset-password.html?token={token}")
        sent = _send_reset_email(email, reset_link)
        if not sent and config.PASSWORD_RESET_DEV_LOG:
            # Local testing only (env opt-in): the link goes to the
            # server log, never into the API response.
            log.warning("password reset link (dev log): %s", reset_link)
    return {"ok": True, "message": GENERIC_MESSAGE}


def reset_password(token, password):
    """Spend a reset token and set the new password. Revokes sessions."""
    if len(password or "") < 6:
        raise HTTPException(400, "Password must be at least 6 characters.")
    token = str(token or "").strip()
    if not token:
        raise HTTPException(400, "This reset link is invalid or expired. "
                                 "Request a new one.")
    owner = store.consume_password_reset_token(
        hashlib.sha256(token.encode()).hexdigest())
    if not owner or not store.update_password_and_revoke_sessions(
            owner, hash_password(password)):
        # Same message for unknown, expired, and already-used tokens.
        raise HTTPException(400, "This reset link is invalid or expired. "
                                 "Request a new one.")
    return {"ok": True,
            "message": "Password updated. Log in with your new password. "
                       "Other signed-in sessions were signed out."}
