"""Mobile landing stickers stay visible without covering hero text."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_mobile_stickers_visible_in_margins():
    """Both landing copies show small stickers at mobile width."""
    for css_path in (ROOT / "ghanti-ui/styles.css", ROOT / "waitlist/styles.css"):
        css = css_path.read_text(encoding="utf-8")
        mobile = css.rsplit("@media (max-width: 640px)", 1)[-1]
        assert ".sticker{display:none}" not in mobile.replace(" ", "")
        assert ".s3, .s4 { display: none; }" not in css
        assert ".s1 { width: 52px; left: 0; top: 128px; }" in css
        assert ".s2 { width: 52px; right: 0; top: 128px; }" in css
        assert ".s3 { width: 48px; left: 0; top: 688px; }" in css
        assert ".s4 { width: 48px; right: 0; top: 688px; }" in css
