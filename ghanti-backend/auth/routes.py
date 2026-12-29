"""Controller: signup and login routes only.

Password hashing, token (JWT) creation, and admin checks live in
auth/logic.py; this file just passes email + password along.
"""

from fastapi import APIRouter

from schemas import AuthRequest, ForgotPasswordRequest, ResetPasswordRequest
from auth import logic as auth_service
from auth import reset as reset_service

router = APIRouter()


@router.post("/api/signup")
def signup(auth_request: AuthRequest):
    """Create a new account and return a login token."""
    return auth_service.signup(auth_request.email, auth_request.password, auth_request.name)


@router.post("/api/login")
def login(auth_request: AuthRequest):
    """Check email + password and return a login token."""
    return auth_service.login(auth_request.email, auth_request.password)


@router.post("/api/forgot-password")
def forgot_password(request: ForgotPasswordRequest):
    """Email a reset link if the account exists; always generic."""
    return reset_service.forgot_password(request.email)


@router.post("/api/reset-password")
def reset_password(request: ResetPasswordRequest):
    """Spend a one-use reset token and set the new password."""
    return reset_service.reset_password(request.token, request.password)
