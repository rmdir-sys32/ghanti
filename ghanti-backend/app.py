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
from auth import oauth as oauth_routes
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
        # Stable Cloudflare Tunnel to the local PC backend
        # (docs/tunnel-local-test.md), replacing ngrok for stranger tests.
        "https://ghanti-dev.pi4labs.xyz",
        "https://tryghanti.vercel.app",
        "http://localhost:8000",
        "http://127.0.0.1:8000",
    ],
    # Tunnel origins for local stranger testing (docs/tunnel-local-test.md):
    # ngrok + Cloudflare quick tunnels. The dashboard itself uses relative
    # URLs, so this only matters if a page on another origin calls this
    # API through the tunnel.
    allow_origin_regex=r"https://[a-z0-9-]+\.(ngrok(-free)?\.(app|io)|trycloudflare\.com)",
    allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-API-Key"],
)


@app.middleware("http")
async def require_mcp_api_key(request: Request, call_next):
    """Guard /mcp with the caller's personal agent key (or JWT).

    Accepts Authorization: Bearer <gh_ key> (Codex
    bearer_token_env_var) or X-API-Key: <gh_ key>. The key is
    validated in api_keys on every request, so a deleted/revoked
    key gets 401 on the very next MCP request. No key = 401.
    """
    if request.url.path.rstrip("/") == "/mcp":
        from calls import verification
        from fastapi import HTTPException
        try:
            owner = verification.identity(request.headers.get("authorization") or request.headers.get("x-api-key", ""), allow_oauth=True)
        except HTTPException:
            metadata = oauth_routes.issuer() + "/.well-known/oauth-protected-resource"
            return JSONResponse(
                {"error": "Connect with OAuth or your personal agent key."},
                status_code=401,
                headers={"WWW-Authenticate":
                         f'Bearer resource_metadata="{metadata}", scope="ghanti.call"'})
        token = verification.mcp_owner.set(owner)
        try:
            return await call_next(request)
        finally:
            verification.mcp_owner.reset(token)
    return await call_next(request)

# Each feature folder owns its routes; see the docstring in each file.
app.include_router(call_routes.router)
app.include_router(auth_routes.router)
app.include_router(oauth_routes.router)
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
        # Build marker: proves which code the running process loaded.
        # Absent/older value on /health = stale backend, restart it.
        "build": "2026-12-30-forgot-traces",
        "dry_run": bool(missing),
        # Names only, never values: absent/empty means real calls ring.
        "sarvam_missing": missing,
        # True only for a Voice Agents workspace key (sk_samvaad_...).
        # A core Sarvam sk_ key gets 401 from the outbound API.
        "sarvam_key_is_voice_agents": config.SARVAM_API_KEY.startswith("sk_samvaad_"),
        "env": config.GHANTI_ENV,
        "db": config.DATABASE_LABEL,
    }


@app.get("/favicon.svg")
@app.get("/favicon.ico")
def favicon():
    """Ghanti logo as favicon (browsers ask for /favicon.ico)."""
    return FileResponse(config.UI / "logo.svg", media_type="image/svg+xml")


# Remote MCP for coding agents: https://ghanti.pi4labs.xyz/mcp
app.mount("/mcp", remote_mcp.mcp.streamable_http_app())

# Social crawlers read the initial HTML without running dashboard scripts.
from html import escape
from fastapi.responses import HTMLResponse

@app.get("/")
@app.get("/demo")
@app.get("/ui/")
@app.get("/ui/index.html")
@app.get("/ui/landing.html")
@app.get("/ui/login.html")
@app.get("/ui/reset-password.html")
@app.get("/ui/dashboard.html")
@app.get("/ui/demo.html")
def shared_page(request: Request):
    path = request.url.path
    filename = {"/": "landing.html", "/demo": "index.html", "/ui/": "index.html"}.get(
        path, path.rsplit("/", 1)[-1])
    base = config.PUBLIC_BASE_URL.rstrip("/")
    title = "Ghanti | Your agent calls. You answer."
    description = "Get a phone call when your coding agent needs a decision. Ask questions and send your reply by voice."
    image = base + "/ui/og.png"
    alt = "Ghanti. Your agent calls. You answer."
    tags = {
        "og:type": "website", "og:site_name": "Ghanti", "og:url": base + path,
        "og:title": title, "og:description": description, "og:image": image,
        "og:image:type": "image/png", "og:image:width": "1200",
        "og:image:height": "630", "og:image:alt": alt,
        "twitter:card": "summary_large_image", "twitter:title": title,
        "twitter:description": description, "twitter:image": image, "twitter:image:alt": alt,
    }
    metadata = []
    for key, value in tags.items():
        attr = "property" if key.startswith("og:") else "name"
        metadata.append(f'<meta {attr}="{key}" content="{escape(value)}">')
    page = (config.UI / filename).read_text(encoding="utf-8")
    return HTMLResponse(page.replace("</title>", "</title>\n" + "\n".join(metadata), 1))


app.mount("/ui", StaticFiles(directory=config.UI, html=True), name="ui")
