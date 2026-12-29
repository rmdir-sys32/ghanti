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


def test_landing_auth_forms_submit_to_the_correct_endpoint():
    import re
    import subprocess

    landing = (UI / "landing.html").read_text(encoding="utf8")
    login = (UI / "login.html").read_text(encoding="utf8")
    script = login.split("<script>")[-1].split("</script>")[0]
    for label, endpoint in [("Sign up", "signup"), ("Sign in", "login")]:
        path = re.search(r'<a href="([^"]+)"><button type="button">' + label, landing)[1]
        subprocess.run(["node", "-e", """
            const assert = require('node:assert/strict')
            const location = new URL(process.argv[1], 'http://localhost')
            const history = {replaceState(a,b,url){location.href=url}}
            const mainBtn={}, toggle={}, msg={}, nameField={}
            const document={getElementById:id=>{assert.equal(id,'name');return nameField}}
        """ + script + """
            let submitted
            post = path => { submitted = path }
            function check(expected) {
                assert.equal(nameField.hidden, expected === 'login')
                assert.equal(mainBtn.textContent, expected === 'signup' ? 'Create account' : 'Login')
                assert.equal(location.searchParams.get('mode') || 'login', expected)
                submit()
                assert.equal(submitted, '/api/' + expected)
            }
            check(process.argv[2])
            toggleMode()
            check(process.argv[2] === 'signup' ? 'login' : 'signup')
        """, path, endpoint], check=True)
