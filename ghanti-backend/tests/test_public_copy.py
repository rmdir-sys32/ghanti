"""Static guard: public copy must match the current product."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_readme_names_sarvam_1_05b_model():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "Sarvam's 1.05B conversation model" in readme
    assert "Sarvam 105B" not in readme


def test_faq_does_not_promise_quiet_hours_or_limits():
    for name in ("index.html", "landing.html"):
        page = (ROOT / "ghanti-ui" / name).read_text(encoding="utf-8")
        assert "Quiet hours and limits" not in page
        assert "calls only when your agent or system asks it to" in page
