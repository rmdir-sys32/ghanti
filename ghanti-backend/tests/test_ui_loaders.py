"""Static checks: every async UI button shows a loader and stays
disabled until its response arrives (success, error or timeout)."""
from pathlib import Path

UI = Path(__file__).resolve().parents[2] / "ghanti-ui"
DASH_JS = (UI / "dashboard.js").read_text(encoding="utf-8")
DASH_HTML = (UI / "dashboard.html").read_text(encoding="utf-8")
LOGIN = (UI / "login.html").read_text(encoding="utf-8")
CSS = (UI / "dashboard.css").read_text(encoding="utf-8")


def test_spinner_style_exists():
    assert ".spinner" in CSS and "ghanti-spin" in CSS
    assert "button[disabled]" in CSS
    assert ".spinner" in DASH_HTML  # inline, works before CSS cache refresh
    assert ".spinner" in LOGIN


def test_busy_helper_disables_and_restores():
    for source in (DASH_JS, DASH_HTML):
        assert "setBusy" in source
        assert "btn.disabled=true" in source.replace(" ", "") or \
            "btn.disabled = true" in source
        assert "aria-busy" in source


def test_dashboard_actions_have_pending_labels():
    for label in ("Verifying...", "Calling...", "Saving...", "Deleting...",
                  "Loading...", "Copying...", "Running..."):
        assert label in DASH_JS, label
    for label in ("Verifying...", "Calling...", "Saving...", "Deleting...",
                  "Generating...", "Copying...", "Loading..."):
        assert label in DASH_HTML, label


def test_login_signup_pending_and_duplicate_guard():
    assert "Logging in..." in LOGIN
    assert "Creating account..." in LOGIN
    assert "if(busy)return" in LOGIN


def test_timeouts_reenable_buttons():
    # api() aborts at 60s, text test at 90s, login at 30s; finally restores.
    assert "60000" in DASH_JS and "90000" in DASH_JS
    assert "30000" in LOGIN
    assert DASH_JS.count("finally") >= 4
    assert DASH_HTML.count("finally") >= 3
