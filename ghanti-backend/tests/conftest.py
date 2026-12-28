"""Test database: ephemeral Postgres or a dedicated Neon test branch.

SQLite is dead, tests included. Before any test module imports the
app, this sets DATABASE_URL to either:
- TEST_DATABASE_URL (a dedicated Neon test branch, never production; tables are
  truncated, never point this at production), or
- a throwaway local Postgres started from postgresql-binaries
  (pip install -r requirements-test.txt; Linux/macOS).

Run each test file in its own pytest process, as before: files share
state within a file and call counts would bleed between files.
"""
import atexit
import os
import pathlib
import socket
import shutil
import subprocess
import tempfile
import time

os.environ.setdefault("GHANTI_ENV", "dev")
os.environ.setdefault("ADMIN_EMAIL", "admin@test.com,second@test.com")

TABLES = ("phone_claims", "verification_daily", "calls", "call_traces", "pending_questions", "api_keys",
          "oauth_clients", "oauth_codes", "oauth_tokens",
          "users", "waitlist", "kv")


def _free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _start_ephemeral_postgres():
    """Start a throwaway Postgres; return its connection URL."""
    try:
        import postgresql_binaries
        bin_dir = pathlib.Path(postgresql_binaries.bin())
    except ImportError:
        initdb = shutil.which("initdb")
        if not initdb:
            raise RuntimeError("Install PostgreSQL tools or postgresql-binaries")
        bin_dir = pathlib.Path(initdb).parent
    data_dir = tempfile.mkdtemp(prefix="ghanti-test-pg-")
    # Postgres refuses to run as root (CI containers): drop to nobody.
    prefix = []
    if hasattr(os, "geteuid") and os.geteuid() == 0:
        os.chown(data_dir, 65534, 65534)
        # nobody cannot traverse the venv/home dirs: copy binaries out.
        copied = "/tmp/ghanti-pgbin-shared"
        if not pathlib.Path(copied, "bin", "initdb").exists():
            shutil.copytree(bin_dir.parent, copied, dirs_exist_ok=True)
        os.chmod(copied, 0o755)
        for path in pathlib.Path(copied).rglob("*"):
            os.chmod(path, 0o755 if path.is_dir() else 0o644)
        for exe in pathlib.Path(copied, "bin").iterdir():
            os.chmod(exe, 0o755)
        bin_dir = pathlib.Path(copied, "bin")
        prefix = ["setpriv", "--reuid=65534", "--regid=65534",
                  "--clear-groups"]
    subprocess.run(prefix + [str(bin_dir / "initdb"), "-D", data_dir,
                             "-U", "ghanti", "--auth=trust"],
                   check=True, capture_output=True)
    port = _free_port()
    proc = subprocess.Popen(
        prefix + [str(bin_dir / "postgres"), "-D", data_dir,
                  "-p", str(port), "-h", "127.0.0.1"] +
                  (["-k", data_dir] if os.name != "nt" else []),
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    def cleanup():
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
        shutil.rmtree(data_dir, ignore_errors=True)
    atexit.register(cleanup)
    url = f"postgresql://ghanti@127.0.0.1:{port}/postgres"
    import psycopg
    for _ in range(100):
        try:
            psycopg.connect(url, connect_timeout=2).close()
            return url
        except Exception:
            time.sleep(0.2)
    raise RuntimeError("Ephemeral Postgres did not start.")


def _truncate(url):
    import psycopg
    with psycopg.connect(url) as conn:
        for table in TABLES:
            conn.execute(f'DROP TABLE IF EXISTS "{table}" CASCADE')
        conn.commit()


if os.getenv("TEST_DATABASE_URL"):
    os.environ["DATABASE_URL"] = os.environ["TEST_DATABASE_URL"]
    _truncate(os.environ["DATABASE_URL"])
else:
    try:
        os.environ["DATABASE_URL"] = _start_ephemeral_postgres()
    except Exception as error:
        raise RuntimeError(
            "Tests need Postgres: set TEST_DATABASE_URL to a dedicated "
            "Neon test branch (never production), or pip install -r "
            "requirements-test.txt for ephemeral Postgres. "
            f"Ephemeral start failed: {error}"
        ) from error

# Baseline suite exercises standard behavior. Review tests enable the tunnel policy.
import config
config.REVIEW_ONLY = False
