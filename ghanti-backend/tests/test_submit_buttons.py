"""Static click-handler tests: dead submit buttons, no network.

Root causes covered:
1. Inline dashboard.html `let verifyBusy` collided with dashboard.js
   `let verifyBusy`: whole inline script died (SyntaxError), so
   requestVerificationCall was undefined and Settings red
   "Call me with a code" did nothing, no network request.
2. testCall: withBusy disables run buttons, then send() setBusy
   returned null on the disabled button and dropped the request.
"""
import pathlib, re

UI = pathlib.Path(__file__).resolve().parents[2] / "ghanti-ui"
HTML = (UI / "dashboard.html").read_text(encoding="utf-8", errors="ignore")
JS_SRC = UI / "dashboard.txt"
JS = (JS_SRC if JS_SRC.exists() else UI / "dashboard.js").read_text(encoding="utf-8", errors="ignore")
LOGIN = (UI / "login.html").read_text(encoding="utf-8", errors="ignore")


def test_inline_script_iife_no_global_collision():
    assert "(() => {" in HTML and "})()" in HTML
    # inline verifyBusy must live inside the IIFE, not top-level global
    assert HTML.index("(() => {") < HTML.index("let verifyBusy")


def test_call_me_with_code_handler_defined():
    assert 'id="callCodeBtn"' in HTML
    assert 'onclick="requestVerificationCall()"' in HTML
    assert "window.requestVerificationCall" in HTML
    assert "function saveOwner" in JS
    assert "async function verifyAction" in JS


def test_send_not_dropped_when_button_already_disabled():
    assert "btn.disabled?()=>{}:setBusy" in JS


def test_all_submit_handlers_present():
    for name in ["verifyAction", "testCall", "hardcoded", "simulate"]:
        assert f"function {name}" in JS or f"async function {name}" in JS
    assert "generateApiKey" in HTML and "addEventListener('click'" in HTML
    assert 'onclick="submit()"' in LOGIN and "function submit()" in LOGIN


def test_cache_bust_bumped():
    assert "chatgpt-oauth-20261228-0035" in HTML


def test_tour_overlay_never_eats_clicks():
    # Driver.js overlay captures clicks outside the highlighted field;
    # first click on Call me with a code only closed the tour.
    assert ".driver-overlay" in HTML
    assert "pointer-events: none !important" in HTML


def test_call_handler_surfaces_errors_not_silent():
    assert "Dashboard script did not load" in HTML
    assert "Already working, please wait..." in HTML
    assert "Already working, please wait..." in JS
    assert "Enter your phone number first." in JS
