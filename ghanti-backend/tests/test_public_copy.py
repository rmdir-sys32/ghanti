"""Static guard: public copy must match the current product."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MAIN_PAGES = [ROOT / "ghanti-ui" / name for name in ("index.html", "landing.html")]
WAITLIST_PAGE = ROOT / "waitlist" / "index.html"


def _faq(page):
    return page.split('<section class="faq"', 1)[1].split("</section>", 1)[0]


def _hero(page):
    return page.split('<section class="hero">', 1)[1].split("</section>", 1)[0]


def test_readme_names_sarvam_1_05b_model():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "Sarvam's 1.05B conversation model" in readme
    assert "Sarvam 105B" not in readme


def test_main_faq_does_not_promise_quiet_hours_or_limits():
    for path in MAIN_PAGES:
        faq = _faq(path.read_text(encoding="utf-8"))
        assert "Quiet hours and limits" not in faq
        assert "Join the waitlist" not in faq
        assert "calls only when your agent or system asks it to" in faq
        assert "Ghanti is live now" in faq
        assert "personal API key" in faq
        assert "OAuth" in faq
        assert "webhook" in faq


def test_waitlist_faq_mentions_waitlist_not_live_signup():
    faq = _faq(WAITLIST_PAGE.read_text(encoding="utf-8"))
    assert "Quiet hours and limits" not in faq
    assert "Join the waitlist above" in faq
    assert "not open to everyone yet" in faq
    assert "Ghanti is live now" not in faq
    assert "calls only when your agent or system asks it to" in faq
    assert "personal API key" in faq
    assert "OAuth" in faq
    assert "webhook" in faq


def test_main_hero_is_live_signup_with_india_note_not_waitlist():
    for path in MAIN_PAGES:
        page = path.read_text(encoding="utf-8")
        hero = _hero(page)
        assert "Join the Waitlist" not in hero
        assert "Early access is opening soon" not in hero
        assert "Sign up" in hero and "Sign in" in hero
        assert "verified Indian (+91) mobile numbers only" in hero
        assert "2136451982458265901" not in page


def test_waitlist_hero_is_waitlist_form_not_live_signup():
    page = WAITLIST_PAGE.read_text(encoding="utf-8")
    hero = _hero(page)
    assert "Join the Waitlist" in hero
    assert "Early access is opening soon" in hero
    assert 'id="email"' in hero
    assert "Sign up" not in hero and "Sign in" not in hero
    assert "Ghanti is live" not in hero
    assert "/api/waitlist" in page
    assert "2136451982458265901" not in page


def test_readme_matches_live_product():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "tryghanti.vercel.app keeps the waitlist page" in readme
    assert "Forgot password?" in readme
    assert "Traces are temporarily open to all accounts" in readme
    assert "one verification call attempt per day" not in readme


def test_public_copy_has_no_hackathon_framing():
    pages = MAIN_PAGES + [WAITLIST_PAGE, ROOT / "ghanti-ui" / "dashboard.html", ROOT / "README.md"]
    for path in pages:
        text = path.read_text(encoding="utf-8")
        assert "Hackathon" not in text
        assert "Year-End" not in text
        assert "Powered by Sarvam Voice Agents" in text or path.name in ("dashboard.html", "README.md")
