#!/usr/bin/env python3
"""Loopback-only MCP facade for Work/Dot to coordinate Browse sessions with Qwen task state.

This server never controls a browser. Browser actions remain in Browse MCP.
"""
from typing import Literal
from fastmcp import FastMCP
import workdot_bridge as bridge

mcp = FastMCP("Webactueel Browse Work-Dot Bridge")
READ = {"readOnlyHint": True, "destructiveHint": False, "openWorldHint": False}
WRITE = {"readOnlyHint": False, "destructiveHint": False, "openWorldHint": False}
STOP = {"readOnlyHint": False, "destructiveHint": True, "openWorldHint": False}


@mcp.tool(annotations=READ)
def browse_workdot_health() -> dict:
    """Return the local bridge identity and the system that owns browser execution."""
    return {"ok": True, "project": bridge.PROJECT, "browser_executor": "Browse MCP", "task_ledger": "Qwen Task Controller"}


@mcp.tool(annotations=WRITE)
def browse_workdot_task_create(session_id: str, title: str = "Browse Work/Dot task") -> dict:
    """Create a bounded, non-autonomous Qwen task bound to one Browse session ID."""
    return bridge.create(session_id, title)


@mcp.tool(annotations=READ)
def browse_workdot_task_status(task_id: str) -> dict:
    """Read durable task progress, session binding, completed receipts and pending reconciliation."""
    return bridge.status(task_id)


@mcp.tool(annotations=WRITE)
def browse_workdot_action_reserve(
    task_id: str,
    session_id: str,
    kind: Literal["session_binding", "action_receipt", "human_handoff", "session_release"],
) -> dict:
    """Reserve one allowlisted action before using Browse MCP. Does not execute browser actions."""
    return bridge.reserve(task_id, session_id, kind)


@mcp.tool(annotations=WRITE)
def browse_workdot_action_record(
    task_id: str,
    action_id: str,
    result: str,
    evidence: str,
    progress: bool = True,
    outcome: Literal["success", "failed", "blocked"] = "success",
    failure_kind: Literal["none", "transient", "method", "authorization", "safety", "missing_input", "external", "unknown"] = "none",
) -> dict:
    """Persist a result for one reserved action. Never replays an uncertain action."""
    return bridge.record(task_id, action_id, result, evidence, progress, outcome, failure_kind)


@mcp.tool(annotations=WRITE)
def browse_workdot_task_verify(task_id: str, criterion: int, evidence: str) -> dict:
    """Verify one acceptance criterion using independent evidence."""
    return bridge.verify(task_id, criterion, evidence)


@mcp.tool(annotations=WRITE)
def browse_workdot_task_finish(task_id: str) -> dict:
    """Complete a task only after all criteria are verified and no reservation remains."""
    return bridge.finish(task_id)


@mcp.tool(annotations=STOP)
def browse_workdot_task_stop(task_id: str, reason: str) -> dict:
    """Stop only the exact Qwen task ID supplied."""
    return bridge.stop(task_id, reason)


if __name__ == "__main__":
    import os
    mcp.run(transport="http", host="127.0.0.1", port=int(os.environ.get("WORKDOT_BRIDGE_PORT", "8791")), path="/mcp")