import asyncio
import json
import os
from fastmcp import Client

TASK_ID = os.environ["WORKDOT_QA_TASK_ID"]

async def main():
    async with Client("http://127.0.0.1:8791/mcp") as client:
        tools = await client.list_tools()
        names = {tool.name for tool in tools}
        expected = {
            "browse_workdot_health",
            "browse_workdot_task_create",
            "browse_workdot_task_status",
            "browse_workdot_action_reserve",
            "browse_workdot_action_record",
            "browse_workdot_task_verify",
            "browse_workdot_task_finish",
            "browse_workdot_task_stop",
        }
        assert names == expected, sorted(names)
        health = await client.call_tool("browse_workdot_health", {})
        assert health.structured_content["browser_executor"] == "Browse MCP"
        assert health.structured_content["task_ledger"] == "Qwen Task Controller"
        status = await client.call_tool("browse_workdot_task_status", {"task_id": TASK_ID})
        data = status.structured_content
        assert data["status"] == "complete", data
        assert data["session_id"] == "browseQA_20261217", data
        assert len(data["completed_action_ids"]) == 3, data
        assert not data["reconciliation_required"], data
        print(json.dumps({"transport":"streamable-http","tools":len(names),"task_status":data["status"],"session_id":data["session_id"],"durable_action_receipts":len(data["completed_action_ids"]),"reconciliation_required":data["reconciliation_required"]},sort_keys=True))

asyncio.run(main())