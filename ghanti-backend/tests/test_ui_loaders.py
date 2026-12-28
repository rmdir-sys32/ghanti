"""Static checks: every async UI button shows a loader and stays
disabled until its response arrives (success, error or timeout)."""
from pathlib import Path

UI = Path(__file__).resolve().parents[2] / "ghanti-ui"
# PC blocks Muse writing .js: dashboard.txt is the newest source,
# renamed over dashboard.js by Alien. Test whichever is present.
_src = UI / "dashboard.txt"
DASH_JS = (_src if _src.exists() else UI / "dashboard.js").read_text(encoding="utf-8")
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


def test_single_spinner_no_oat_duplicate():
    # Oat adds [aria-busy=true]::before spinner; ours is .spinner element.
    # Suppress Oat's everywhere so exactly one spinner shows, centred.
    for source in (LOGIN, DASH_HTML, CSS):
        assert 'button[aria-busy="true"]::before' in source
        assert "content:none!important" in source
        assert "justify-content:center" in source


def test_timeouts_reenable_buttons():
    # Login 15s, normal API 30s, call 60s, text test 45s explicit max.
    assert "15000" in LOGIN and "AbortError" in LOGIN
    assert "fetchWithTimeout" in DASH_JS and "fetchWithTimeout" in DASH_HTML
    assert "timeoutMs=30000" in DASH_JS
    assert "60000" in DASH_JS and "45000" in DASH_JS
    assert "90000" not in DASH_JS
    # No bare fetch outside the timeout helper / simulate abort block.
    assert DASH_JS.count("await fetch(") == 2
    assert DASH_HTML.count("await fetch(") == 1
    assert "Server is taking too long" in DASH_JS
    assert "Server is taking too long" in DASH_HTML
    assert DASH_JS.count("finally") >= 4
    assert DASH_HTML.count("finally") >= 3
