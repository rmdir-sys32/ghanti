"""Run dashboard helpers with Node without a browser or database."""
import pathlib
import shutil
import subprocess
import unittest

UI = pathlib.Path(__file__).resolve().parents[2] / "ghanti-ui"


@unittest.skipUnless(shutil.which("node"), "Node is required")
class DashboardRegressionTests(unittest.TestCase):
    def test_table_date_has_four_digit_year_and_no_time(self):
        js = (UI / "dashboard.js").read_text(encoding="utf8")
        helper = js[js.index("function tableDate("):js.index("const $")]
        subprocess.run(
            ["node", "-e", helper + """
const assert = require('node:assert/strict')
const timestamp = new Date(2026, 11, 27, 12, 34).getTime() / 1000
assert.equal(tableDate(timestamp), '27/12/2026')
assert.equal(tableDate(null), '—')
assert.equal(tableDate('invalid'), '—')
"""], check=True,
        )

    def test_logout_cancel_preserves_token(self):
        js = (UI / "dashboard.js").read_text(encoding="utf8")
        start = js.index("document.getElementById('logout').onclick")
        handler = js[start:js.index("\nfetchWithTimeout(", start)]
        subprocess.run(
            ["node", "-e", """
const assert = require('node:assert/strict')
let removed = false, prevented = false
const link = {}
const document = {getElementById: () => link}
const localStorage = {removeItem: () => { removed = true }}
const window = {confirm: () => false}
""" + handler + """
link.onclick({preventDefault: () => { prevented = true }})
assert.equal(prevented, true)
assert.equal(removed, false)
window.confirm = () => true
link.onclick({preventDefault: () => { throw Error('unexpected cancel') }})
assert.equal(removed, true)
"""], check=True,
        )


if __name__ == "__main__":
    unittest.main()
