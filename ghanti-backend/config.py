"""Settings for Ghanti Core, read from environment variables once.

Every value comes from the environment (the .env / server settings),
with a safe empty or local default so the app still starts for dry-run
testing. Names here are used across feature folders, and the
env var names are the deployment contract: do not rename either.

Change a value by changing the env var and restarting the backend;
nothing in this file should need editing for normal use.
"""
import os
from pathlib import Path

# Folders: backend root and dashboard HTML. Data lives in Neon.
ROOT = Path(__file__).resolve().parent


def _load_dotenv_file():
    """Load ghanti-backend/.env into the environment, if it exists.

    Simple KEY=value lines only, no extra dependency. Values already
    set in the real environment win, so server settings override .env.
    Without this, GHANTI_ENV=dev|prod in .env would do nothing.
    """
    dotenv_path = ROOT / ".env"
    if not dotenv_path.exists():
        return
    for line in dotenv_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


_load_dotenv_file()
UI = ROOT.parent / "ghanti-ui"

# PostgreSQL only (Neon works), SQLite is dead.
#   GHANTI_ENV=dev  + DATABASE_URL=<dedicated dev database pooled URL> (local)
#   GHANTI_ENV=prod + DATABASE_URL=<production database pooled URL> (VM only)
# GHANTI_ENV is only a label. Never point local dev or tests at production.
# DATABASE_URL_UNPOOLED is only for one-off migrations.
GHANTI_ENV = os.getenv("GHANTI_ENV", "dev").strip().lower()
if GHANTI_ENV not in ("dev", "prod"):
    raise RuntimeError("GHANTI_ENV must be dev or prod (Neon branch label).")
DATABASE_URL = os.getenv("DATABASE_URL", "").strip()
if not DATABASE_URL.startswith(("postgres://", "postgresql://")):
    raise RuntimeError(
        "DATABASE_URL is required: set it in ghanti-backend/.env to your "
        "PostgreSQL pooled connection string, then restart. "
        "Ghanti has no SQLite fallback."
    )
DATABASE_LABEL = "neon-postgres"

# Sarvam Voice Agents: who we are and which voice agent places calls.
# If these are empty, Ghanti runs in dry-run mode and no phone rings.
SARVAM_API_KEY = os.getenv("SARVAM_API_KEY", "").strip().strip('"').strip("'")
SARVAM_ORG_ID = os.getenv("SARVAM_ORG_ID", "").strip()
SARVAM_WORKSPACE_ID = os.getenv("SARVAM_WORKSPACE_ID", "").strip()
SARVAM_APP_ID = os.getenv("SARVAM_APP_ID", "").strip()
SARVAM_APP_VERSION = int(os.getenv("SARVAM_APP_VERSION", "1").strip() or "1")

# Phone numbers: the rented Sarvam number that calls, and the owner.
AGENT_PHONE_NUMBER = os.getenv("AGENT_PHONE_NUMBER", "").strip()
SARVAM_CONNECTION_ID = os.getenv("SARVAM_CONNECTION_ID", "").strip()
# Fallback display/user_name only when a user has no saved name.
OWNER_NAME = os.getenv("OWNER_NAME", "User")

# Public URL Sarvam uses to send the call result back to Ghanti.
PUBLIC_BASE_URL = os.getenv("PUBLIC_BASE_URL", "http://localhost:8000").strip().rstrip("/")

# Ghanti's own secrets: API key for callers, JWT secret for logins.
GHANTI_API_KEY = os.getenv("GHANTI_API_KEY", "")
# Blank in .env (copied from .env.example) must not erase the default.
JWT_SECRET = os.getenv("JWT_SECRET", "").strip() or "ghanti-dev-secret"

# Master verification code: only a salted PBKDF2 hash is stored, never
# the code itself. Override with GHANTI_MASTER_VERIFICATION_HASH in .env
# (same pbkdf2_sha256$iterations$salt_b64$hash_b64 format) to rotate it.
# Blank in .env must not erase the built-in hash (see JWT_SECRET).
MASTER_VERIFICATION_HASH = os.getenv(
    "GHANTI_MASTER_VERIFICATION_HASH", ""
).strip() or "pbkdf2_sha256$600000$CIkCoEac9zUBoC91AJBAEg==$9/uD27mDrvaZrmytQY1YYtlK8npZzsRGt8TVy/9N/Kg="

# Comma-separated admin emails (ADMIN_EMAIL). Only these see the
# hidden admin console; everyone else sees a normal dashboard.
ADMIN_EMAILS = {
    admin_email.strip().lower()
    for admin_email in os.getenv("ADMIN_EMAIL", "").split(",") if admin_email.strip()
}

# Forgot password: reset-link lifetime + SMTP sending. Without
# SMTP_HOST no email leaves the server and the API still answers
# generically (no account enumeration); set SMTP_* in .env (PC + VM)
# to turn real sending on. GHANTI_PASSWORD_RESET_DEV_LOG=1 logs the
# link server-side for local testing only, never in the API reply.
def _env_int(name, default):
    try:
        return int(os.getenv(name, "").strip() or default)
    except ValueError:
        return default


PASSWORD_RESET_TTL_MINUTES = _env_int("GHANTI_PASSWORD_RESET_TTL_MINUTES", 30)
PASSWORD_RESET_DEV_LOG = os.getenv("GHANTI_PASSWORD_RESET_DEV_LOG", "").strip() == "1"
SMTP_HOST = os.getenv("SMTP_HOST", "").strip()
SMTP_PORT = _env_int("SMTP_PORT", 587)
SMTP_USERNAME = os.getenv("SMTP_USERNAME", "").strip()
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
SMTP_FROM = os.getenv("SMTP_FROM", "").strip()
SMTP_USE_TLS = os.getenv("SMTP_USE_TLS", "1").strip() != "0"
