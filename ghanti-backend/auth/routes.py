"""Controller: signup and login routes only.

Password hashing, token (JWT) creation, and admin checks live in
auth/logic.py; this file just passes email + password along.
"""

from fastapi import APIRouter

from schemas import AuthRequest
from auth import logic as auth_service

router = APIRouter()


@router.post("/api/signup")
def signup(auth_request: AuthRequest):
    """Create a new account and return a login token."""
    return auth_service.signup(auth_request.email, auth_request.password, auth_request.name)


@router.post("/api/login")
def login(auth_request: AuthRequest):
    """Check email + password and return a login token."""
    return auth_service.login(auth_request.email, auth_request.password)
