"""Static guard: public copy must match the current product."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_readme_names_sarvam_1_05b_model():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "Sarvam's 1.05B conversation model" in readme
    assert "Sarvam 105B" not in readme


def test_faq_does_not_promise_quiet_hours_or_limits():
    pages = [ROOT / "ghanti-ui" / name for name in ("index.html", "landing.html")]
    pages.append(ROOT / "waitlist" / "index.html")
    for path in pages:
        page = path.read_text(encoding="utf-8")
        faq = page.split('<section class="faq"', 1)[1].split("</section>", 1)[0]
        assert "Quiet hours and limits" not in faq
        assert "Join the waitlist" not in faq
        assert "calls only when your agent or system asks it to" in faq
        assert "Ghanti is live now" in faq
        assert "personal API key" in faq
        assert "OAuth" in faq
        assert "webhook" in faq
