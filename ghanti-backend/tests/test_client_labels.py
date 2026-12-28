"""Regression tests for MCP client labels. No calls are placed."""
import asyncio
import unittest
from unittest.mock import AsyncMock, patch

import remote_mcp


class ClientLabelTests(unittest.TestCase):
    def test_labels_are_stored_with_method_and_owner(self):
        for supplied, expected in [
            ("Codex", "Codex"),
            (" Claude Code ", "Claude Code"),
            ("Cursor", "Cursor"),
            ("", "Unknown client"),
            ("   ", "Unknown client"),
            ("x" * 200, "x" * 120),
        ]:
            with self.subTest(supplied=supplied):
                trigger = AsyncMock(return_value={"id": "test-call"})
                token = remote_mcp.mcp_owner.set("owner@example.com")
                try:
                    with patch.object(remote_mcp.call_service, "trigger_call", trigger):
                        result = asyncio.run(remote_mcp.call_me(
                            "Build done", "Deploy?", client_name=supplied))
                finally:
                    remote_mcp.mcp_owner.reset(token)
                request, owner = trigger.await_args.args
                self.assertEqual(request.agent_name, expected)
                self.assertEqual(request.source, "mcp")
                self.assertEqual(owner, "owner@example.com")
                self.assertEqual(result["id"], "test-call")

    def test_omitted_name_remains_unknown(self):
        trigger = AsyncMock(return_value={})
        token = remote_mcp.mcp_owner.set("owner@example.com")
        try:
            with patch.object(remote_mcp.call_service, "trigger_call", trigger):
                asyncio.run(remote_mcp.call_me("Done"))
        finally:
            remote_mcp.mcp_owner.reset(token)
        self.assertEqual(trigger.await_args.args[0].agent_name, "Unknown client")


if __name__ == "__main__":
    unittest.main()
