"""Voice verification for the single-worker MVP. Restarting clears pending codes."""
import asyncio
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
recent = []
failed_confirms = {}  # owner -> [monotonic times], master-code guessing guard
lock = asyncio.Lock()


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
    masked = key[:11] + "••••" + key[-4:]
    record = db.create_api_key(owner, key_hash(key), masked, label)
    return {"key": key, **record}


def identity(header):
    """Who is calling: JWT email, or agent key validated in api_keys.

    Agent keys are checked against the database on EVERY request
    (hash lookup, active rows only, last_used_at stamped). There is
    no in-memory cache, so a key the user deletes/revokes in the
    dashboard fails on the very next MCP/webhook/API request.
    """
    token = (header or "").removeprefix("Bearer ").strip()
    if token.startswith("gh_"):
        owner = db.authenticate_api_key(token)
        if owner:
            return owner
        raise HTTPException(401, "Invalid agent key")
    return jwt_email(header)


def profile(owner):
    return db.get("verified-phone:" + owner, {}) if owner else {}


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
    name, phone = _validate_owner(name or signup_name(owner), phone)
    from calls.logic import actual_calls_used
    async with lock:
        if config.DEMO_CALL_LIMIT and actual_calls_used() + sum(not item["ready"] for item in pending.values()) >= config.DEMO_CALL_LIMIT:
            raise HTTPException(429, "Demo call limit reached.")
        now = time.monotonic()
        for old_owner in list(pending):
            if pending[old_owner]["expires"] <= now:
                del pending[old_owner]
        recent[:] = [item for item in recent if now-item[0] < 3600]
        if len(recent) >= 7 or sum(1 for _, user, number in recent if user == owner or number == phone) >= 3 or any(now-t < 60 and (u == owner or n == phone) for t,u,n in recent):
            raise HTTPException(429, "Verification call limit reached. Try again later.")
        recent.append((now, owner, phone))
        code = f"{secrets.randbelow(1000000):06d}"
        challenge = dict(phone=phone, name=name, code=code, expires=now+300, tries=5, ready=False)
        pending[owner] = challenge
    try:
        result = await sarvam.place_sarvam_call(dict(id="otp-"+secrets.token_hex(16), phone_number=phone, agent_name="Ghanti verification", summary="Your Ghanti verification code is " + " ".join(code), question=""), name)
        if result.get("dry_run") or not result.get("attempt_id"):
            raise ValueError("No verification call placed")
    except Exception:
        if pending.get(owner) is challenge:
            pending.pop(owner)
        raise HTTPException(503, "Verification call unavailable. Number not saved.")
    db.set("verification_calls_used", db.get("verification_calls_used", 0) + 1)
    challenge["ready"] = True
    return {"message":"Enter the six digits spoken on the call. This number has not been saved."}


async def confirm(owner, code, name="", phone=""):
    """Verify by spoken OTP, or by master code with no call placed.

    Master path needs the name + phone from Settings (or the pending
    challenge's pair), saves the verified destination, and never
    touches Sarvam or the demo-call counter.
    """
    code = (code or "").strip()
    async with lock:
        c = pending.get(owner)
        if c and time.monotonic() >= c["expires"]:
            pending.pop(owner, None)
            c = None
        # Master code first: it places no call, so verification-call,
        # demo-call and failed-confirm limits must never block it.
        # Wrong guesses still fall through to the rate limit below.
        if _is_master_code(code):
            clean_name, clean_phone = _validate_owner(
                name or (c or {}).get("name", "") or signup_name(owner),
                phone or (c or {}).get("phone", ""),
            )
            db.set("verified-phone:"+owner, {"owner_name":clean_name,"owner_phone_number":clean_phone})
            pending.pop(owner, None)
            failed_confirms.pop(owner, None)
            return {"message":"Phone verified and saved."}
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
        db.set("verified-phone:"+owner, {"owner_name":c["name"],"owner_phone_number":c["phone"]})
        pending.pop(owner)
        failed_confirms.pop(owner, None)
    return {"message":"Phone verified and saved."}
