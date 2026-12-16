#!/usr/bin/env python3
"""Narrow local bridge between Browse sessions and the existing Qwen task ledger.

This adapter deliberately has no browser, shell, filesystem, network, or model tools.
Browser work stays in Browse MCP; durable task state and action receipts stay in qwen-task.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from typing import Any

QWEN_TASK = os.environ.get("QWEN_TASK_BIN", "/usr/local/bin/qwen-task")
PROJECT = "webactueel-browser-qa"
TASK_ID = re.compile(r"^[0-9a-f]{32}$")
ACTION_ID = re.compile(r"^[0-9a-f]{32}$")
SESSION_ID = re.compile(r"^[A-Za-z0-9_-]{8,96}$")
SAFE_APPROACH = {
    "session_binding": "browse_session_binding_v1",
    "action_receipt": "browse_action_receipt_v1",
    "human_handoff": "browse_human_handoff_v1",
    "session_release": "browse_session_release_v1",
}
SAFE_ACTIONS = {
    "session_binding": "Confirm the exact Browse session is bound to this Qwen task.",
    "action_receipt": "Record a completed Browse action with a durable receipt.",
    "human_handoff": "Record the human takeover and handoff completion state.",
    "session_release": "Record that the Browse session was safely released.",
}
CRITERIA = (
    "The exact Browse session ID is associated with this task and is returned unchanged by a fresh Qwen ledger status read.",
    "A reserved Browse action has a durable result receipt and no action remains pending after a fresh status read.",
    "Human handoff and session release are recorded as separate verified outcomes before the task is completed.",
)
SECRET_PATTERNS = (
    re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----", re.I),
    re.compile(r"\bBearer\s+[A-Za-z0-9._~+/=-]{16,}", re.I),
    re.compile(r"\b(?:sk-[A-Za-z0-9_-]{16,}|gh[pousr]_[A-Za-z0-9]{20,}|xox[baprs]-[A-Za-z0-9-]{16,})\b", re.I),
    re.compile(r"(?i)(password|passwd|api[_-]?key|access[_-]?token|refresh[_-]?token)\s*[:=]\s*\S+"),
)


class BridgeError(RuntimeError):
    pass


def _safe_text(value: str, field: str, limit: int) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        raise BridgeError(f"invalid_{field}")
    if any(pattern.search(value) for pattern in SECRET_PATTERNS):
        raise BridgeError(f"secret_like_{field}_rejected")
    return value.strip()


def _run(args: list[str], payload: dict[str, Any] | None = None) -> dict[str, Any]:
    try:
        result = subprocess.run(
            [QWEN_TASK, *args],
            input=None if payload is None else json.dumps(payload, ensure_ascii=False),
            text=True,
            capture_output=True,
            timeout=20,
            check=False,
            env={**os.environ, "LC_ALL": "C.UTF-8"},
        )
    except subprocess.TimeoutExpired as exc:
        raise BridgeError("qwen_task_outcome_unknown; inspect status before retrying") from exc
    except OSError as exc:
        raise BridgeError("qwen_task_unavailable") from exc
    output = (result.stdout or "").strip()
    if result.returncode != 0:
        message = (result.stderr or output or f"qwen-task exit {result.returncode}").strip()
        raise BridgeError(message[:500])
    try:
        data = json.loads(output)
    except json.JSONDecodeError as exc:
        raise BridgeError("invalid_qwen_task_json") from exc
    if not isinstance(data, dict) or data.get("ok") is False:
        raise BridgeError("invalid_qwen_task_result")
    return data


def create(session_id: str, title: str = "Browse Work/Dot integration") -> dict[str, Any]:
    if not SESSION_ID.fullmatch(session_id):
        raise BridgeError("invalid_browse_session_id")
    title = _safe_text(title, "title", 160)
    goal = (
        f"Bind Browse session {session_id} to this durable Qwen task. "
        "Browse MCP remains the only browser executor. Use only the isolated QA fixture. "
        "Never replay an uncertain action; reconcile its Qwen receipt first."
    )
    args = ["new", "--title", title, "--goal", goal, "--project", PROJECT,
            "--max-rounds", "3", "--max-seconds", "1800", "--max-actions", "10"]
    for criterion in CRITERIA:
        args.extend(["--criterion", criterion])
    return _run(args)


def status(task_id: str) -> dict[str, Any]:
    if not TASK_ID.fullmatch(task_id):
        raise BridgeError("invalid_task_id")
    data = _run(["status", task_id])
    goal = data.get("goal", "")
    match = re.search(r"Bind Browse session ([A-Za-z0-9_-]{8,96}) to this durable Qwen task\.", goal)
    if data.get("project") != PROJECT or not match:
        raise BridgeError("task_is_not_a_bound_browse_workdot_task")
    pending = [
        event for event in data.get("events", [])
        if isinstance(event, dict) and event.get("type") == "action_reserved" and event.get("status") == "reserved"
    ]
    completed = [
        event for event in data.get("events", [])
        if isinstance(event, dict) and event.get("type") == "action_reserved" and event.get("status") == "completed"
    ]
    return {
        "task_id": task_id,
        "project": PROJECT,
        "session_id": match.group(1),
        "status": data.get("status"),
        "decision": data.get("decision"),
        "next_action": data.get("next_action"),
        "criteria": data.get("criteria", []),
        "pending_action_ids": [e.get("action_id") for e in pending],
        "completed_action_ids": [e.get("action_id") for e in completed],
        "actions": data.get("actions"),
        "max_actions": data.get("max_actions"),
        "elapsed_seconds": data.get("elapsed_seconds"),
        "reconciliation_required": bool(pending),
    }


def reserve(task_id: str, session_id: str, kind: str) -> dict[str, Any]:
    if not TASK_ID.fullmatch(task_id) or not SESSION_ID.fullmatch(session_id):
        raise BridgeError("invalid_task_or_session_id")
    if kind not in SAFE_ACTIONS:
        raise BridgeError("unsupported_action_kind")
    current = status(task_id)
    if current["session_id"] != session_id:
        raise BridgeError("browse_session_binding_mismatch")
    if current["status"] != "active" or current["decision"] != "CONTINUE":
        raise BridgeError("task_not_eligible_for_new_action")
    if current["reconciliation_required"]:
        raise BridgeError("pending_action_requires_reconciliation")
    result = _run(["reserve", task_id, "--action", SAFE_ACTIONS[kind],
                   "--approach", SAFE_APPROACH[kind], "--kind", "verify"])
    return {"task_id": task_id, "session_id": session_id, **result}


def record(task_id: str, action_id: str, result: str, evidence: str,
           progress: bool = True, outcome: str = "success", failure_kind: str = "none") -> dict[str, Any]:
    if not TASK_ID.fullmatch(task_id) or not ACTION_ID.fullmatch(action_id):
        raise BridgeError("invalid_task_or_action_id")
    result = _safe_text(result, "result", 1000)
    evidence = _safe_text(evidence, "evidence", 2000)
    if type(progress) is not bool:
        raise BridgeError("progress_must_be_boolean")
    if outcome not in {"success", "failed", "blocked"}:
        raise BridgeError("invalid_outcome")
    allowed_failures = {"none", "transient", "method", "authorization", "safety", "missing_input", "external", "unknown"}
    if failure_kind not in allowed_failures or ((outcome == "success") != (failure_kind == "none")):
        raise BridgeError("invalid_failure_kind")
    return _run(["record", task_id, action_id], {
        "result": result, "evidence": evidence, "progress": progress,
        "outcome": outcome, "failure_kind": failure_kind,
    })


def verify(task_id: str, criterion: int, evidence: str) -> dict[str, Any]:
    if not TASK_ID.fullmatch(task_id) or type(criterion) is not int or not 0 <= criterion < len(CRITERIA):
        raise BridgeError("invalid_task_or_criterion")
    evidence = _safe_text(evidence, "evidence", 2000)
    current = status(task_id)
    if current["reconciliation_required"]:
        raise BridgeError("pending_action_requires_reconciliation")
    return _run(["verify", task_id, "--criterion", str(criterion), "--evidence", evidence])


def finish(task_id: str) -> dict[str, Any]:
    if not TASK_ID.fullmatch(task_id):
        raise BridgeError("invalid_task_id")
    current = status(task_id)
    if current["reconciliation_required"]:
        raise BridgeError("pending_action_requires_reconciliation")
    if len(current["criteria"]) != len(CRITERIA) or not all(c.get("verified") is True and c.get("evidence") for c in current["criteria"]):
        raise BridgeError("acceptance_criteria_not_independently_verified")
    return _run(["finish", task_id])


def stop(task_id: str, reason: str) -> dict[str, Any]:
    if not TASK_ID.fullmatch(task_id):
        raise BridgeError("invalid_task_id")
    reason = _safe_text(reason, "reason", 200)
    return _run(["stop", task_id, "--reason", reason])


def main() -> int:
    parser = argparse.ArgumentParser(description="Browse + Work/Dot durable task bridge (local QA only)")
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("create"); p.add_argument("--session-id", required=True); p.add_argument("--title", default="Browse Work/Dot integration")
    p = sub.add_parser("status"); p.add_argument("task_id")
    p = sub.add_parser("reserve"); p.add_argument("task_id"); p.add_argument("--session-id", required=True); p.add_argument("--kind", choices=tuple(SAFE_ACTIONS), required=True)
    p = sub.add_parser("record"); p.add_argument("task_id"); p.add_argument("action_id"); p.add_argument("--result", required=True); p.add_argument("--evidence", required=True)
    p = sub.add_parser("verify"); p.add_argument("task_id"); p.add_argument("--criterion", type=int, required=True); p.add_argument("--evidence", required=True)
    p = sub.add_parser("finish"); p.add_argument("task_id")
    p = sub.add_parser("stop"); p.add_argument("task_id"); p.add_argument("--reason", required=True)
    args = parser.parse_args()
    try:
        if args.command == "create": result = create(args.session_id, args.title)
        elif args.command == "status": result = status(args.task_id)
        elif args.command == "reserve": result = reserve(args.task_id, args.session_id, args.kind)
        elif args.command == "record": result = record(args.task_id, args.action_id, args.result, args.evidence)
        elif args.command == "verify": result = verify(args.task_id, args.criterion, args.evidence)
        elif args.command == "finish": result = finish(args.task_id)
        else: result = stop(args.task_id, args.reason)
        print(json.dumps(result, ensure_ascii=False, sort_keys=True))
        return 0
    except BridgeError as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())