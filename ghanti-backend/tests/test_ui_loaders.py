"""Dashboard loading controls and request timeout regression checks."""
from pathlib import Path
import shutil
import subprocess
import pytest

UI = Path(__file__).resolve().parents[2] / "ghanti-ui"


@pytest.mark.skipif(not shutil.which("node"), reason="Node required")
def test_busy_button_restores_original_content():
    js = (UI / "dashboard.js").read_text(encoding="utf8")
    helper = js[js.index("function setBusy("):js.index("async function fetchWithTimeout(")]
    subprocess.run(["node", "-e", helper + """
const assert = require('node:assert/strict')
const attrs = {}
const btn = {disabled:false, innerHTML:'Call', setAttribute:(k,v)=>attrs[k]=v,
  removeAttribute:k=>delete attrs[k]}
const restore = setBusy(btn, 'Calling...')
assert.equal(btn.disabled, true)
assert.equal(attrs['aria-busy'], 'true')
assert.match(btn.innerHTML, /spinner/)
assert.equal(setBusy(btn, 'Again'), null)
restore()
assert.equal(btn.disabled, false)
assert.equal(btn.innerHTML, 'Call')
assert.equal(attrs['aria-busy'], undefined)
"""], check=True)


def test_spinner_styles_and_login_pending():
    css = (UI / "dashboard.css").read_text(encoding="utf8")
    login = (UI / "login.html").read_text(encoding="utf8")
    assert ".spinner" in css and "ghanti-spin" in css
    assert 'button[aria-busy="true"]::before' in css
    assert "Logging in..." in login and "Creating account..." in login
    assert "if(busy)return" in login


def test_requests_have_timeout_and_cleanup():
    js = (UI / "dashboard.js").read_text(encoding="utf8")
    helper = js[js.index("async function fetchWithTimeout("):js.index("let profileKnown")]
    assert "AbortController" in helper
    assert "abort()" in helper
    assert "finally" in helper and "clearTimeout" in helper
    assert "45000" in js
