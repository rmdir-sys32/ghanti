"""Ghanti Core backend: this file only wires the app together.

How Ghanti works, in simple words:
1. The owner explicitly tells a coding agent/device: call me.
2. It sends a webhook / API request here, or uses the MCP tools.
3. Ghanti asks Sarvam Voice Agents to ring the owner's phone and speak
   the summary. A call request always rings, nothing blocks it.
4. The owner's spoken reply comes back through a Sarvam webhook and is
   saved, so the coding agent can read it.

Where the code lives (Django-style feature folders):
- calls/        one call end to end: routes, logic, sarvam, ask/simulate
- auth/         signup/login routes + logic
- admin/        waitlist + hidden super-admin routes
- db.py         Neon Postgres storage, schemas.py request shapes, config.py env
- Views are the ghanti-ui HTML pages, served at /ui.

Until the Sarvam env vars are set, calls run in dry-run mode: the full
flow is tested but no real phone call is made and no credits are spent.
"""

from contextlib import asynccontextmanager

import config
import db
import remote_mcp
from admin import routes as admin_routes
from auth import routes as auth_routes
from calls import routes as call_routes
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles


@asynccontextmanager
async def lifespan(app):
    """Migrate once at startup, then run the MCP session manager."""
    db.init_database()
    async with remote_mcp.mcp.session_manager.run():
        yield


app = FastAPI(title="Ghanti Core", lifespan=lifespan)

# Login/signup pages use relative API URLs (same origin, works for
# anyone). CORS only for the public waitlist origin + local dev, so
# a page served from tryghanti.vercel.app can also reach this API.
# Never localhost in production links: PUBLIC_BASE_URL on the VM is
# https://ghanti.pi4labs.xyz (localhost default is local dev only).
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "https://ghanti.pi4labs.xyz",
        "https://tryghanti.vercel.app",
        "http://localhost:8000",
        "http://127.0.0.1:8000",
    ],
    # Ngrok tunnels for local stranger testing (docs/ngrok-local-test.md):
    # the dashboard itself uses relative URLs, so this only matters if a
    # page on another origin calls this API through the tunnel.
    allow_origin_regex=r"https://[a-z0-9-]+\.ngrok(-free)?\.(app|io)",
    allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-API-Key"],
)


@app.middleware("http")
async def require_mcp_api_key(request: Request, call_next):
    """Guard /mcp with GHANTI_API_KEY when one is configured.

    Accepts X-API-Key or Authorization: Bearer <key>, so Codex can
    send it either way. No key configured = open (local dev only).
    """
    if request.url.path.rstrip("/") == "/mcp":
        from calls import verification
        from fastapi import HTTPException
        try:
            owner = verification.identity(request.headers.get("authorization") or request.headers.get("x-api-key", ""))
        except HTTPException:
            return JSONResponse({"error":"Connect using your personal agent key from Settings."}, status_code=401)
        token = verification.mcp_owner.set(owner)
        try:
            return await call_next(request)
        finally:
            verification.mcp_owner.reset(token)
    return await call_next(request)

# Each feature folder owns its routes; see the docstring in each file.
app.include_router(call_routes.router)
app.include_router(auth_routes.router)
app.include_router(admin_routes.router)


@app.get("/health")
def health_check():
    """Say whether the backend is up and whether real calls are enabled.

    dry_run=True means Sarvam is not configured yet, so trigger requests
    are recorded but no phone actually rings.
    """
    from calls import sarvam
    missing = sarvam.missing_config()
    return {
        "ok": True,
        "dry_run": bool(missing),
        # Names only, never values: absent/empty means real calls ring.
        "sarvam_missing": missing,
        # True only for a Voice Agents workspace key (sk_samvaad_...).
        # A core Sarvam sk_ key gets 401 from the outbound API.
        "sarvam_key_is_voice_agents": config.SARVAM_API_KEY.startswith("sk_samvaad_"),
        "env": config.GHANTI_ENV,
        "db": config.DATABASE_LABEL,
    }


# Remote MCP for coding agents: https://ghanti.pi4labs.xyz/mcp
app.mount("/mcp", remote_mcp.mcp.streamable_http_app())

# Dashboard / demo pages (plain HTML files from the ghanti-ui folder).
app.mount("/ui", StaticFiles(directory=config.UI, html=True), name="ui")


@app.get("/demo")
def demo_page():
    """Serve the demo dashboard page."""
    return FileResponse(config.UI / "index.html")


@app.get("/")
def landing_page():
    """Serve the public landing page, if it exists in the UI folder."""
    landing_page_path = config.UI / "landing.html"
    return (
        FileResponse(landing_page_path) if landing_page_path.exists() else {"ok": True}
    )
