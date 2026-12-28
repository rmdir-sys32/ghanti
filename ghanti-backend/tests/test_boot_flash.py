"""Dashboard reload must not flash setup/Connect before settings load."""
from pathlib import Path

UI = Path(__file__).resolve().parents[2] / "ghanti-ui"
HTML = (UI / "dashboard.html").read_text()
JS = (UI / "dashboard.js").read_text()
CSS = (UI / "dashboard.css").read_text()


def test_body_starts_booting_not_setup_required():
    assert '<body class="booting">' in HTML
    assert '<body class="setup-required">' not in HTML


def test_boot_skeleton_hides_sections():
    assert 'id="bootSkeleton"' in HTML
    assert "body.booting main > *:not(#bootSkeleton)" in CSS
    assert "body.booting #bootSkeleton" in CSS


def test_route_waits_for_settings():
    assert "let profileKnown = false" in JS
    assert "if (!profileKnown) return" in JS
    assert "document.body.classList.remove('booting')" in JS


def test_load_error_leaves_boot():
    assert "Could not load your dashboard" in JS
