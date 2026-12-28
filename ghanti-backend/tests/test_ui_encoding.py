"""Static guard: UI files must not contain mojibake sequences."""
from pathlib import Path

UI = Path(__file__).resolve().parents[2] / "ghanti-ui"
MOJIBAKE = ["â€", "Â·", "Ã", "�"]


def test_ui_files_have_no_mojibake():
    for path in sorted(UI.glob("*.html")) + sorted(UI.glob("*.js")) + [UI / "dashboard.txt"]:
        text = path.read_text(encoding="utf-8")
        for bad in MOJIBAKE:
            assert bad not in text, f"{bad!r} in {path.name}"


def test_back_to_calls_arrow_uses_escape():
    for name in ("dashboard.js", "dashboard.txt"):
        assert "&lsaquo; Back to calls" in (UI / name).read_text(encoding="utf-8")
