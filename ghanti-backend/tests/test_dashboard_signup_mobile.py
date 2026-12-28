"""Regression checks for signup routing and narrow API key layouts."""
from pathlib import Path

UI = Path(__file__).resolve().parents[2] / "ghanti-ui"


def test_signup_uses_normal_onboarding_without_forcing_a_second_tour():
    login = (UI / "login.html").read_text(encoding="utf8")
    assert '"dashboard.html#settings"' in login
    assert '"dashboard.html?tour=1#settings"' not in login
    js = (UI / "dashboard.js").read_text(encoding="utf8")
    assert "if (r.status === 401)" in js
    assert "localStorage.removeItem('ghanti_token')" in js
    assert "location.replace('login.html')" in js


def test_mobile_keys_are_labeled_and_do_not_require_a_wide_table():
    css = (UI / "dashboard.css").read_text(encoding="utf8")
    mobile = css.split("/* Show API keys as labeled rows on narrow screens. */", 1)[1]
    assert "@media (max-width: 640px)" in mobile
    assert "min-width: 0" in mobile
    for label in ("Key", "Label", "Created", "Last used", "Status", "Action"):
        assert f'content: "{label}"' in mobile
