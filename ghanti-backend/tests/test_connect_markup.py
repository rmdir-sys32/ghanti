"""Connect cards must satisfy dashboard initialization requirements."""
from pathlib import Path
import re

HTML = (Path(__file__).resolve().parents[2] / "ghanti-ui/dashboard.html").read_text(encoding="utf-8")


def test_integration_cards_have_initialization_targets():
    cards = re.findall(r'<section class="integration">(.*?)</section>', HTML, re.S)
    assert cards
    for card in cards:
        assert re.search(r"<h3(?:\s[^>]*)?>", card), "Integration initialization requires a heading"
        if "data-client-tablist" not in card:
            assert "<code>" in card, "Copy button requires a code block"
