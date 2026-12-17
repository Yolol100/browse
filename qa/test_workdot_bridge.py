import json
import unittest
from unittest.mock import patch
import workdot_bridge as bridge


def fake_run(payload):
    return {"ok": True, **(payload or {})}


class WorkDotBridgeTests(unittest.TestCase):
    def test_create_binds_session_and_disables_autonomous_execution(self):
        with patch.object(bridge, "_run", return_value={"ok": True, "task_id": "a" * 32}) as run:
            result = bridge.create("browseQA_20261217")
        self.assertEqual(result["task_id"], "a" * 32)
        args = run.call_args.args[0]
        self.assertIn("--project", args)
        self.assertIn("webactueel-browser-qa", args)
        self.assertNotIn("--autonomous", args)
        self.assertIn("browseQA_20261217", args[args.index("--goal") + 1])

    def test_rejects_invalid_session_id(self):
        with self.assertRaises(bridge.BridgeError):
            bridge.create("../../production")

    def test_status_requires_project_and_session_binding(self):
        raw = {"project": bridge.PROJECT, "goal": "Bind Browse session browseQA_20261217 to this durable Qwen task.",
               "status": "active", "decision": "CONTINUE", "criteria": [], "events": []}
        with patch.object(bridge, "_run", return_value=raw):
            self.assertEqual(bridge.status("a" * 32)["session_id"], "browseQA_20261217")
        raw["project"] = "general"
        with patch.object(bridge, "_run", return_value=raw):
            with self.assertRaises(bridge.BridgeError):
                bridge.status("a" * 32)

    def test_pending_action_blocks_reservation_and_finish(self):
        state = {"session_id": "browseQA_20261217", "status": "active", "decision": "CONTINUE",
                 "reconciliation_required": True, "criteria": [], "pending_action_ids": ["b" * 32]}
        with patch.object(bridge, "status", return_value=state):
            with self.assertRaisesRegex(bridge.BridgeError, "pending_action"):
                bridge.reserve("a" * 32, "browseQA_20261217", "action_receipt")
            with self.assertRaisesRegex(bridge.BridgeError, "pending_action"):
                bridge.finish("a" * 32)

    def test_reservation_is_limited_to_fixed_action_allowlist(self):
        state = {"session_id": "browseQA_20261217", "status": "active", "decision": "CONTINUE",
                 "reconciliation_required": False, "criteria": []}
        with patch.object(bridge, "status", return_value=state), patch.object(bridge, "_run", return_value={"action_id": "c" * 32}) as run:
            bridge.reserve("a" * 32, "browseQA_20261217", "human_handoff")
        args = run.call_args.args[0]
        self.assertIn("browse_human_handoff_v1", args)
        self.assertNotIn("--autonomous", args)
        with self.assertRaises(bridge.BridgeError):
            bridge.reserve("a" * 32, "browseQA_20261217", "shell")

    def test_record_rejects_secrets_and_invalid_outcomes(self):
        with self.assertRaisesRegex(bridge.BridgeError, "secret_like"):
            bridge.record("a" * 32, "b" * 32, "Authorization: Bearer abcdefghijklmnopqrstuvwxyz", "local")
        with self.assertRaises(bridge.BridgeError):
            bridge.record("a" * 32, "b" * 32, "result", "evidence", outcome="success", failure_kind="unknown")

    def test_record_uses_durable_qwen_checkpoint(self):
        with patch.object(bridge, "_run", return_value={"ok": True, "status": "active"}) as run:
            bridge.record("a" * 32, "b" * 32, "Action completed", "Browse MCP status receipt", True)
        self.assertEqual(run.call_args.args[0], ["record", "a" * 32, "b" * 32])
        self.assertEqual(run.call_args.args[1]["evidence"], "Browse MCP status receipt")

    def test_finish_requires_all_criteria_and_no_pending_actions(self):
        state = {"reconciliation_required": False, "criteria": [{"verified": True, "evidence": "proof"}]}
        with patch.object(bridge, "status", return_value=state):
            with self.assertRaisesRegex(bridge.BridgeError, "not_independently_verified"):
                bridge.finish("a" * 32)
        state["criteria"] = [{"verified": True, "evidence": "one"}, {"verified": True, "evidence": "two"}, {"verified": True, "evidence": "three"}]
        with patch.object(bridge, "status", return_value=state), patch.object(bridge, "_run", return_value={"status": "complete"}) as run:
            self.assertEqual(bridge.finish("a" * 32)["status"], "complete")
            self.assertEqual(run.call_args.args[0], ["finish", "a" * 32])

    def test_criterion_index_is_bounded(self):
        with patch.object(bridge, "status", return_value={"reconciliation_required": False}):
            with self.assertRaises(bridge.BridgeError):
                bridge.verify("a" * 32, 3, "proof")

    def test_stop_is_scoped_to_one_task(self):
        with patch.object(bridge, "_run", return_value={"status": "stopped"}) as run:
            bridge.stop("a" * 32, "QA stopped")
        self.assertEqual(run.call_args.args[0], ["stop", "a" * 32, "--reason", "QA stopped"])


if __name__ == "__main__":
    unittest.main(verbosity=2)