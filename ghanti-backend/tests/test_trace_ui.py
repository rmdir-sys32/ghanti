"""Static checks: trace logs are a structured, colour-coded timeline.

Not a table, not a plain <pre> blob: time muted, step chip coloured by
category, readable detail, spacing, left timeline dot/line.
"""
from pathlib import Path

UI = Path(__file__).resolve().parents[2] / "ghanti-ui"
DASH_JS = (UI / "dashboard.js").read_text(encoding="utf-8")
DASH_TXT = (UI / "dashboard.txt").read_text(encoding="utf-8")
DASH_HTML = (UI / "dashboard.html").read_text(encoding="utf-8")
CSS = (UI / "dashboard.css").read_text(encoding="utf-8")


def test_trace_renderer_is_timeline_not_table_or_pre():
    for source in (DASH_JS, DASH_TXT):
        assert "function renderTrace" in source
        assert "trace-list" in source and "trace-item" in source
        assert "trace-chip" in source and "trace-time" in source
        assert "trace-detail" in source and "trace-dot" in source
        # old plain-line trace rendering is gone
        assert "'['+t.step+'] '" not in source
        assert "createElement('pre')" not in source.split("Trace:")[1].split("function render()")[0]


def test_trace_categories_colour_coded():
    for category in ("trigger", "call", "tool", "answer", "done",
                     "error", "sample"):
        assert f"trace-{category}" in CSS, category
        assert f"trace-{category}" in DASH_HTML, category  # inline, pre-cache
    for step in ("trigger_received", "sarvam_outbound_request", "tool_call",
                 "answer_question", "done", "error", "sample_record_saved"):
        assert step.split("_")[0] in DASH_JS, step


def test_trace_spacing_and_readable_detail():
    assert ".trace-list" in CSS and "gap:" in CSS.split(".trace-list")[1][:200]
    assert ".trace-detail" in CSS and "line-height" in CSS
    assert ".trace-time" in CSS  # small muted time
    assert 'id="simOut"' in DASH_HTML and "<pre id=\"simOut\"" not in DASH_HTML
    assert "dashboard.js?v=" in DASH_HTML  # cache bust (any version)
