"""Voice verification for the single-worker MVP. Restarting clears pending codes."""
import asyncio
import logging
import base64
import hashlib
import re
import secrets
import time
from contextvars import ContextVar
from fastapi import HTTPException
import config
import db
from auth.logic import jwt_email
from calls import sarvam

mcp_owner = ContextVar("mcp_owner", default="")
pending = {}
review_access = {}


def review_destination():
    phone = config.OWNER_PHONE_NUMBER.strip()
    if not re.fullmatch(r"\+[1-9][0-9]{7,14}", phone):
        raise HTTPException(503, "Review phone is unavailable.")
    return phone
failed_confirms = {}  # owner -> [monotonic times], master-code guessing guard
lock = asyncio.Lock()
log = logging.getLogger(__name__)


def _is_master_code(code):
    """Constant-time check against the salted hash in config. No plaintext stored."""
    try:
        scheme, iterations, salt_b64, hash_b64 = config.MASTER_VERIFICATION_HASH.split("$")
        if scheme != "pbkdf2_sha256":
            return False
        expected = base64.b64decode(hash_b64)
        actual = hashlib.pbkdf2_hmac(
            "sha256", code.encode(), base64.b64decode(salt_b64), int(iterations)
        )
    except Exception:
        return False
    return secrets.compare_digest(actual, expected)


def _validate_owner(name, phone):
    """Same name/phone rules for voice OTP and master code. Returns cleaned pair."""
    name = (name or "").strip()
    phone = (phone or "").strip()
    if not name:
        raise HTTPException(400, "Enter your name.")
    if not re.fullmatch(r"\+[1-9][0-9]{7,14}", phone):
        raise HTTPException(400, "Enter the number with country code, for example +919876543210.")
    return name, phone


def _confirm_rate_limited(owner):
    """True after 10 failed confirms in an hour for this account."""
    now = time.monotonic()
    failed_confirms[owner] = [t for t in failed_confirms.get(owner, []) if now - t < 3600]
    return len(failed_confirms[owner]) >= 10


def key_hash(token):
    """SHA-256 of a presented agent key. Plain keys are never stored."""
    return hashlib.sha256(token.encode()).hexdigest()


def create_agent_key(owner, label="Agent key"):
    """Generate a key, store only its hash in api_keys, show it once.

    The full key is returned this one time; the table keeps the hash
    plus a masked prefix for the dashboard list.
    """
    key = "gh_" + secrets.token_urlsafe(32)
    masked = key[:11] + "â€¢â€¢â€¢â€¢" + key[-4:]
    record = db.create_api_key(owner, key_hash(key), masked, label)
    return {"key": key, **record}


def identity(header, allow_oauth=False):
    """Who is calling: JWT email, or agent key validated in api_keys.

    Agent keys are checked against the database on EVERY request
    (hash lookup, active rows only, last_used_at stamped). There is
    no in-memory cache, so a key the user deletes/revokes in the
    dashboard fails on the very next MCP/webhook/API request.
    """
    token = (header or "").strip()
    if token[:7].lower() == "bearer ":
        token = token[7:].strip()
    if allow_oauth and token.startswith("gho_"):
        from auth import oauth
        owner = oauth.authenticate_access_token(token)
        if owner:
            return owner
        raise HTTPException(401, "Invalid or expired OAuth token")
    if token.startswith("gh_"):
        owner = db.authenticate_api_key(token)
        if owner:
            return owner
        raise HTTPException(401, "Invalid agent key")
    return jwt_email(header)


def profile(owner):
    """Verified destination from users columns only (no kv fallback).

    Legacy kv rows are backfilled into the columns and deleted on
    DB open (db._migrate_verified_phones), so reading columns is
    enough and a deleted/stale kv row can never resurrect a number.
    """
    if config.REVIEW_ONLY:
        if owner not in review_access:
            return {}
        return {"owner_name": review_access[owner], "owner_phone_number": "review"}
    user = db.get_user(owner) if owner else None
    if not user or not user.get("phone_number"):
        return {}
    return {
        "owner_name": user.get("name", ""),
        "owner_phone_number": user["phone_number"],
    }


def _save_verified(owner, name, phone):
    """Write verified phone to users columns; account must exist."""
    try:
        saved = db.save_verified_phone(owner, name, phone)
    except db.PhoneAlreadyUsed:
        raise HTTPException(409, "This phone number is already linked to another account.") from None
    if not saved:
        raise HTTPException(400, "Account not found. Sign up again, then verify.")


def _verified_response(phone, already=False):
    """Success payload the dashboard can show without a second guess.

    Carries the masked saved number so the UI can prove the save
    landed even if the following settings refresh is slow.
    """
    return {
        "message": ("Phone already verified and saved." if already
                    else "Phone verified and saved."),
        "verified": True,
        "owner_phone_set": True,
        "owner_phone_masked": "***" + phone[-4:],
    }


def signup_name(owner):
    """Name saved at signup for this account, or empty."""
    user = db.get_user(owner) if owner else None
    return (user or {}).get("name", "") or ""


def fallback_username(owner):
    """User-<last5> when no saved name. No user.id column exists,
    so last5 = last 5 hex chars of sha256(email): stable per account,
    never exposes the email itself."""
    suffix = hashlib.sha256((owner or "").strip().lower().encode()).hexdigest()[-5:]
    return "User-" + suffix


def display_name(owner):
    """Verified name, else signup name, else User-<last5>."""
    return profile(owner).get("owner_name") or signup_name(owner) or fallback_username(owner)


async def start(owner, name, phone):
    if config.REVIEW_ONLY:
        if phone:
            raise HTTPException(403, "Only the review host can receive calls.")
        phone = review_destination()
    name, phone = _validate_owner(name or signup_name(owner), phone)
    missing = sarvam.missing_config()
    if missing:
        if config.REVIEW_ONLY:
            raise HTTPException(503, "Review calling is unavailable.")
        # Local backend without Sarvam env (or PUBLIC_BASE_URL still
        # localhost through ngrok): no call can ring. Say exactly
        # which names to set instead of a generic 503.
        raise HTTPException(503, "Verification call unavailable: Sarvam is not configured on this backend (missing: " + ", ".join(missing) + "). Number not saved. Owner: set these in ghanti-backend/.env and restart the backend, or verify with the master code.")
    if phone != config.OWNER_PHONE_NUMBER.strip():
        if await asyncio.to_thread(db.phone_used_elsewhere, owner, phone):
            raise HTTPException(409, "This phone number is already linked to another account.")
        if not await asyncio.to_thread(db.reserve_verification_call, key_hash(phone)):
            raise HTTPException(429, "This number has reached its daily verification call limit. Try again after midnight IST.")
    async with lock:
        now = time.monotonic()
        for old_owner in list(pending):
            if pending[old_owner]["expires"] <= now:
                del pending[old_owner]
        code = f"{secrets.randbelow(1000000):06d}"
        challenge = dict(phone=phone, name=name, code=code, expires=now+300, tries=5, ready=False)
        pending[owner] = challenge
    try:
        result = await sarvam.place_sarvam_call(dict(id="otp-"+secrets.token_hex(16), phone_number=phone, agent_name="Ghanti verification", summary="Your Ghanti verification code is " + " ".join(code), question=""), name)
        if result.get("dry_run") or not result.get("attempt_id"):
            raise ValueError("No verification call placed")
    except Exception as error:
        if pending.get(owner) is challenge:
            pending.pop(owner)
        if config.REVIEW_ONLY:
            raise HTTPException(503, "Review call failed. Contact the host.") from None
        # Reason category only in the response; full provider detail
        # stays in the server log (it can echo phone numbers).
        log.warning("verification call failed for %s: %s", owner, error)
        match = re.search(r"Sarvam outbound (\d{3})", str(error))
        if match and match.group(1) in ("401", "403"):
            # Sarvam 401 = X-API-Key not valid for this org/workspace.
            # Header/payload are the documented ones and the same code
            # rings from the VM, so the local .env set is mismatched:
            # wrong key type (core sk_ vs Voice Agents sk_samvaad_) or
            # org/workspace/app/connection from a different workspace.
            detail = ("Verification call unavailable: Sarvam rejected the call "
                      f"({match.group(1)} auth). Number not saved. Owner: SARVAM_API_KEY must be the "
                      "Voice Agents workspace key (sk_samvaad_...) and SARVAM_ORG_ID, "
                      "SARVAM_WORKSPACE_ID, SARVAM_APP_ID, SARVAM_APP_VERSION=2, "
                      "SARVAM_CONNECTION_ID, AGENT_PHONE_NUMBER must all be the exact "
                      "same set as the VM .env; restart the backend after fixing.")
        elif match:
            detail = f"Verification call unavailable: Sarvam rejected the call ({match.group(1)}). Number not saved."
        elif isinstance(error, ValueError):
            detail = "Verification call unavailable: no call was placed (dry-run/config). Number not saved."
        else:
            detail = "Verification call unavailable: could not reach Sarvam. Number not saved."
        raise HTTPException(503, detail + " Try again, or verify with the master code.")
    challenge["ready"] = True
    if config.REVIEW_ONLY:
        return {"message": "Ask the host for the six-digit code."}
    return {"message":"Enter the six digits spoken on the call. This number has not been saved."}


async def confirm(owner, code, name="", phone=""):
    """Verify by spoken OTP, or by master code with no call placed.

    Master path needs the name + phone from Settings (or the pending
    challenge's pair), saves the verified destination, and never
    touches Sarvam.
    """
    # Spoken codes are often typed with spaces; master code may
    # contain '#'. Normalise whitespace only, never other characters.
    code = re.sub(r"\s+", "", code or "")
    phone = (phone or "").strip()
    async with lock:
        c = pending.get(owner)
        if c and time.monotonic() >= c["expires"]:
            pending.pop(owner, None)
            c = None
        # Master code first: it places no call, so the failed-confirm
        # guard must never block it.
        # Wrong guesses still fall through to the rate limit below.
        if config.REVIEW_ONLY and phone:
            raise HTTPException(403, "Phone changes are disabled during review.")
        if not config.REVIEW_ONLY and _is_master_code(code):
            clean_name, clean_phone = _validate_owner(
                name or (c or {}).get("name", "") or signup_name(owner),
                phone or (c or {}).get("phone", ""),
            )
            _save_verified(owner, clean_name, clean_phone)
            pending.pop(owner, None)
            failed_confirms.pop(owner, None)
            return _verified_response(clean_phone)
        # Duplicate click / retry after success: the pending code is
        # already consumed, so without this the second submit 400s
        # with "Request a new verification call" and overwrites the
        # success message, looking exactly like verification failed.
        # Idempotent only when the submitted number is the saved one.
        saved = profile(owner)
        if saved and phone and phone == saved["owner_phone_number"]:
            pending.pop(owner, None)
            failed_confirms.pop(owner, None)
            return _verified_response(phone, already=True)
        if _confirm_rate_limited(owner):
            raise HTTPException(429, "Too many incorrect codes. Try again later.")
        if not c:
            failed_confirms.setdefault(owner, []).append(time.monotonic())
            raise HTTPException(400, "Request a new verification call.")
        if not c["ready"]:
            raise HTTPException(409, "Verification call is starting.")
        if not re.fullmatch("[0-9]{6}",code) or not secrets.compare_digest(c["code"],code):
            failed_confirms.setdefault(owner, []).append(time.monotonic())
            c["tries"] -= 1
            if not c["tries"]:
                pending.pop(owner)
            raise HTTPException(400, "Incorrect code. Number not saved.")
        if config.REVIEW_ONLY:
            review_access[owner] = c["name"]
            pending.pop(owner)
            return {"verified": True, "message": "Host approved this review."}
        _save_verified(owner, c["name"], c["phone"])
        pending.pop(owner)
        failed_confirms.pop(owner, None)
        return _verified_response(c["phone"])
