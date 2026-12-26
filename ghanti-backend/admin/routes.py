"""Controller: public waitlist, neutral /api/me, and hidden data tables.

Admin hiding is deliberate: normal users must see nothing admin-shaped.
- /api/me returns only the user's email. The extra "link" field appears
  only for admin emails, so the dashboard can show the admin link
  without revealing to anyone else that an admin page exists.
- The /api/data/tables routes return 404 (not 403) for non-admins, so
  they look like routes that do not exist at all. That check lives in
  auth_service.require_admin.
"""

import json
import time

import config
from fastapi import APIRouter, Header, HTTPException
import db as store
from schemas import WaitlistRequest
from auth import logic as auth_service

router = APIRouter()


@router.post("/api/waitlist")
def join_waitlist(waitlist_request: WaitlistRequest):
    """Add an email to the public waitlist from the landing page."""
    email = waitlist_request.email.strip().lower()
    # Simple sanity check only; real confirmation would need a mail send.
    if "@" not in email or "." not in email.split("@")[-1] or len(email) > 254:
        raise HTTPException(400, "valid email required")
    joined_at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    was_added = store.add_waitlist(email, joined_at)
    return {"ok": True, "added": was_added}


@router.get("/api/me")
def get_current_user(authorization: str = Header(default="")):
    """Return who is logged in. Admins also get a link to the console."""
    email = auth_service.jwt_email(authorization)
    response_body = {"email": email}
    if email in config.ADMIN_EMAILS:
        response_body["link"] = {"label": "Super Admin", "href": "console.html"}
    return response_body


@router.get("/api/data/tables")
def list_data_tables(authorization: str = Header(default="")):
    """List database tables with columns and row counts. Admins only."""
    auth_service.require_admin(authorization)
    return store.tables()


@router.get("/api/data/tables/{name}")
def get_data_table_rows(name: str, authorization: str = Header(default="")):
    """Return the rows of one database table. Admins only.

    Password hashes and tokens are hidden even from the admin: the
    admin needs to see that records exist, never the secrets inside.
    """
    auth_service.require_admin(authorization)
    rows = store.table_rows(name)
    if rows is None:
        raise HTTPException(404, "table not found")
    for row in rows:
        for column_name in list(row):
            # The old key-value backup of users holds password hashes.
            # Replace each user record with a plain "registered" marker.
            if column_name == "v" and row.get("k") == "users":
                try:
                    users = json.loads(row[column_name])
                    row[column_name] = json.dumps(
                        {email_address: {"registered": True} for email_address in users}
                    )
                except Exception:
                    row[column_name] = "[hidden]"
    return {"name": name, "rows": rows}
