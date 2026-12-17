import asyncio
import unittest
from unittest.mock import patch
from fastmcp import Client
import workdot_bridge_mcp as server


class WorkDotMCPTests(unittest.TestCase):
    def test_tools_are_exposed_through_mcp(self):
        async def run():
            async with Client(server.mcp) as client:
                tools = await client.list_tools()
                names = {tool.name for tool in tools}
                self.assertEqual(names, {
                    "browse_workdot_health",
                    "browse_workdot_task_create",
                    "browse_workdot_task_status",
                    "browse_workdot_action_reserve",
                    "browse_workdot_action_record",
                    "browse_workdot_task_verify",
                    "browse_workdot_task_finish",
                    "browse_workdot_task_stop",
                })
        asyncio.run(run())

    def test_health_names_the_single_owners(self):
        async def run():
            async with Client(server.mcp) as client:
                result = await client.call_tool("browse_workdot_health", {})
                self.assertEqual(result.structured_content["browser_executor"], "Browse MCP")
                self.assertEqual(result.structured_content["task_ledger"], "Qwen Task Controller")
        asyncio.run(run())

    def test_task_calls_delegate_to_existing_ledger_bridge(self):
        async def run():
            with patch.object(server.bridge, "create", return_value={"task_id": "a" * 32}) as create:
                async with Client(server.mcp) as client:
                    result = await client.call_tool("browse_workdot_task_create", {"session_id": "browseQA_20261217"})
            self.assertEqual(result.structured_content["task_id"], "a" * 32)
            create.assert_called_once_with("browseQA_20261217", "Browse Work/Dot task")
        asyncio.run(run())

    def test_browser_execution_is_not_exposed(self):
        async def run():
            async with Client(server.mcp) as client:
                tools = await client.list_tools()
                names = {tool.name for tool in tools}
                self.assertFalse(any("navigate" in name or "click" in name or "execute" in name for name in names))
        asyncio.run(run())


if __name__ == "__main__":
    unittest.main(verbosity=2)