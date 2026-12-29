"""Auth logic: signup, login, and login tokens (JWT).

The dashboard login is a simple JWT signed with a secret from config: it
carries the user's email and an expiry time, and lasts 24 hours. The
admin check stays hidden on purpose: a non-admin gets HTTP 404 "not
found", so nobody can tell that an admin area exists at all.
"""

import base64
import hashlib
import hmac
import json
import time

import config
from fastapi import HTTPException
import db as store


def _base64url_encode(data: bytes) -> str:
    """Encode bytes the JWT way: URL-safe base64 without "=" padding."""
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def _jwt_signature(header: str, payload: str) -> str:
    """Sign the header and payload with the secret, so tampering shows."""
    signature_bytes = hmac.new(
        config.JWT_SECRET.encode(), f"{header}.{payload}".encode(), hashlib.sha256
    ).digest()
    return _base64url_encode(signature_bytes)


def hash_password(password):
    """Hash a password the way login checks it (SHA-256 hex)."""
    return hashlib.sha256(password.encode()).hexdigest()


def make_jwt(email, token_version=None):
    """Create a signed login token for this email, valid for 24 hours.

    Carries the account token_version (tv): a password reset bumps
    it, so every token issued before the reset stops working.
    """
    if token_version is None:
        user = store.get_user(email)
        token_version = user.get("token_version", 0) if user else 0
    header = _base64url_encode(json.dumps({"alg": "HS256", "typ": "JWT"}).encode())
    payload = _base64url_encode(
        json.dumps({"sub": email, "tv": int(token_version),
                    "exp": int(time.time()) + 86400}).encode()
    )
    signature = _jwt_signature(header, payload)
    return f"{header}.{payload}.{signature}"


def signup(email, password, name=""):
    """Register a new user with their name and return a login token.

    Only a SHA-256 hash of the password is stored, never the password.
    The name is the per-user display/user_name; Settings can update it
    later through phone verification.
    """
    name = (name or "").strip()
    if not name:
        raise HTTPException(400, "Enter your name.")
    if store.get_user(email):
        raise HTTPException(400, "already registered")
    token = make_jwt(email)
    store.add_user(email, hash_password(password), name)
    return {"token": token}


def login(email, password):
    """Check email and password, then return a fresh login token."""
    user = store.get_user(email)
    if not user or user["hash"] != hash_password(password):
        # Same message for unknown email and wrong password, so the
        # response never reveals which emails are registered.
        raise HTTPException(401, "wrong email or password")
    return {"token": make_jwt(email, user.get("token_version", 0))}


def jwt_email(authorization):
    """Return the email inside a valid "Bearer <token>" header.

    Raises HTTP 401 if the token is malformed, was tampered with (bad
    signature), or has expired.
    """
    token = authorization.removeprefix("Bearer ").strip()
    try:
        header, payload, signature = token.split(".")
        expected_signature = _jwt_signature(header, payload)
        # compare_digest avoids leaking the signature through timing.
        if not hmac.compare_digest(signature, expected_signature):
            raise ValueError
        # JWT strips "=" padding; add it back before decoding.
        payload_data = json.loads(
            base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4))
        )
        if payload_data.get("exp", 0) < time.time():
            raise ValueError
        email = str(payload_data.get("sub", "")).lower()
        # Session revocation: tokens from before a password reset
        # carry an older tv than the account row and are rejected.
        # Old tokens without tv count as tv=0 (still valid until the
        # first reset bumps the account to 1).
        user = store.get_user(email) if email else None
        if user is not None and int(payload_data.get("tv", 0) or 0) != int(user.get("token_version", 0) or 0):
            raise ValueError
        return email
    except Exception:
        raise HTTPException(401, "login required")


def require_admin(authorization):
    """Return the admin's email, or hide the admin area behind a 404."""
    email = jwt_email(authorization)
    if email not in config.ADMIN_EMAILS:
        # 404, not 403: a non-admin should not learn an admin area exists.
        raise HTTPException(404, "not found")
    return email
