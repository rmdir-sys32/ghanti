"""Connect instructions cover ChatGPT, Claude Code/Desktop, Codex, Cursor, generic.

Static checks on dashboard Connect section + README: every client gets
the remote MCP URL and the personal key via GHANTI_PERSONAL_KEY env var,
never a pasted key.
"""
import json
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[2]
DASHBOARD = (ROOT / "ghanti-ui" / "dashboard.html").read_text(encoding="utf-8")
README = (ROOT / "README.md").read_text(encoding="utf-8")
URL = "https://ghanti.pi4labs.xyz/mcp"


def test_all_clients_named_with_url():
    for text in (DASHBOARD, README):
        for client in ("ChatGPT", "Claude Code", "Claude Desktop", "Codex", "Cursor"):
            assert client in text
        assert text.count(URL) >= 6  # one config per client + generic


def test_claude_code_command():
    # Dashboard: Claude first, PowerShell env var + http header, copy button.
    assert '$env:GHANTI_PERSONAL_KEY="&lt;new key&gt;"' in DASHBOARD
    cmd = ("claude mcp add --transport http ghanti " + URL +
           ' --header "Authorization: Bearer $env:GHANTI_PERSONAL_KEY"')
    assert cmd in DASHBOARD
    assert 'id="claudeInstallWindows"' in DASHBOARD
    assert "copyConnectBlock('claudeInstallWindows',this)" in DASHBOARD
    # Claude block comes before Codex/Cursor/generic on Connect.
    assert DASHBOARD.index("Claude Code") < DASHBOARD.index("<strong>Codex</strong>")
    assert DASHBOARD.index("<strong>Codex</strong>") < DASHBOARD.index("<strong>Cursor</strong>")
    assert "dashboard.js?v=" in DASHBOARD
    # macOS/Linux bash/zsh variant in dashboard + README.
    for text in (DASHBOARD, README):
        assert 'export GHANTI_PERSONAL_KEY=' in text
        assert ('claude mcp add --transport http ghanti ' + URL +
                ' --header "Authorization: Bearer $GHANTI_PERSONAL_KEY"') in text
    for block_id in ("claudeInstallMacos", "claudeInstallLinux"):
        assert f'id="{block_id}"' in DASHBOARD
        assert f"copyConnectBlock('{block_id}',this)" in DASHBOARD


def test_codex_and_cursor_env_var_configs():
    for text in (DASHBOARD, README):
        assert 'bearer_token_env_var = "GHANTI_PERSONAL_KEY"' in text
        assert "Bearer ${env:GHANTI_PERSONAL_KEY}" in text  # Cursor syntax
        assert ".cursor/mcp.json" in text


def test_generic_json_and_x_api_key_and_dev_tunnel():
    for text in (DASHBOARD, README):
        assert '"type": "http"' in text
        assert "X-API-Key" in text
        assert "https://ghanti-dev.pi4labs.xyz/mcp" in text


def test_json_blocks_parse_and_no_pasted_key():
    for text in (DASHBOARD, README):
        for block in re.findall(r"\{\s*\n\s*\"mcpServers\".*?\n\}", text, re.S):
            cfg = json.loads(block)
            ghanti = cfg["mcpServers"]["ghanti"]
            # Direct-HTTP configs carry url; Claude Desktop mcp-remote
            # fallback carries it in args instead.
            assert ghanti.get("url", URL) == URL
            if "url" not in ghanti:
                assert URL in ghanti["args"]
        assert not re.search(r"gh_[A-Za-z0-9_-]{8,}", text)  # no real key


def test_claude_desktop_connector_and_fallback():
    for text in (DASHBOARD, README):
        assert "Add custom connector" in text
        assert "Request headers" in text
        assert "claude_desktop_config.json" in text
        assert "mcp-remote" in text
        assert "Authorization:${AUTH_HEADER}" in text
        assert "Bearer <new key>" in text or "Bearer &lt;new key&gt;" in text


def test_copy_button_under_every_connect_block():
    # Claude Code, Claude Desktop URL, Claude Desktop fallback config,
    # Codex, Cursor, generic: one small Copy button each.
    for block_id in ("claudeInstallWindows", "claudeInstallMacos",
                     "claudeInstallLinux", "claudeDesktopUrl",
                     "claudeDesktopConfigWindows", "claudeDesktopConfigMacos",
                     "claudeDesktopConfigLinux", "chatgptUrl", "codexConfig", "cursorConfig",
                     "genericConfig"):
        assert f'id="{block_id}"' in DASHBOARD
        assert f"copyConnectBlock('{block_id}',this)" in DASHBOARD
    assert DASHBOARD.count('aria-label="Copy') >= 10
    assert "window.copyConnectBlock" in DASHBOARD


def test_connect_tabs_keyboard_and_memory():
    for client in ("claude-code", "claude-desktop", "chatgpt", "codex", "cursor", "generic"):
        assert f'data-client="{client}"' in DASHBOARD
        assert f'data-client-panel="{client}"' in DASHBOARD
    for os_name in ("windows", "macos", "linux"):
        assert DASHBOARD.count(f'data-os="{os_name}"') >= 2
    assert 'role="tablist"' in DASHBOARD and 'role="tabpanel"' in DASHBOARD
    assert 'aria-selected' in DASHBOARD
    for key in ("ArrowRight", "ArrowLeft", "Home", "End"):
        assert key in DASHBOARD
    assert "ghantiConnectClient" in DASHBOARD
    assert "ghantiConnectOs" in DASHBOARD
    assert "localStorage" in DASHBOARD


def test_claude_desktop_os_config_paths():
    for text in (DASHBOARD, README):
        assert "Library/Application Support/Claude" in text
        assert ".config/Claude" in text


def test_chatgpt_oauth_tab():
    for text in (DASHBOARD, README):
        assert "ChatGPT" in text
        assert "ghanti.call" in text
        assert "OAuth" in text
    assert 'data-client="chatgpt"' in DASHBOARD
    assert 'data-client-panel="chatgpt"' in DASHBOARD
    assert f'<code id="chatgptUrl">{URL}</code>' in DASHBOARD
    assert "replaceAll('https://ghanti.pi4labs.xyz', location.origin)" not in DASHBOARD
    assert "copyConnectBlock('chatgptUrl',this)" in DASHBOARD
