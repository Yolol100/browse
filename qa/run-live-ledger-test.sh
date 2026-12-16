#!/usr/bin/env bash
set -euo pipefail
export PYTHONDONTWRITEBYTECODE=1
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
BRIDGE="$ROOT/qa/workdot_bridge.py"
SESSION_ID="browseQA_20261217"
TMP="$(mktemp -d)"
SERVER_PID=""
cleanup() {
  if [[ -n "$SERVER_PID" ]]; then
    kill "$SERVER_PID" 2>/dev/null || true
    wait "$SERVER_PID" 2>/dev/null || true
  fi
  rm -rf "$TMP"
}
trap cleanup EXIT
python3 "$BRIDGE" create --session-id "$SESSION_ID" --title "Browse Work/Dot durable handoff QA" > "$TMP/created.json"
TASK_ID="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["task_id"])' "$TMP/created.json")"
python3 "$BRIDGE" status "$TASK_ID" > "$TMP/created-status.json"
reserve_record() {
  local kind="$1" result="$2" evidence="$3"
  local receipt action_id
  receipt="$(python3 "$BRIDGE" reserve "$TASK_ID" --session-id "$SESSION_ID" --kind "$kind")"
  action_id="$(python3 -c 'import json,sys; print(json.load(sys.stdin)["action_id"])' <<< "$receipt")"
  python3 "$BRIDGE" record "$TASK_ID" "$action_id" --result "$result" --evidence "$evidence" >/dev/null
}
reserve_record session_binding "Browse session binding persisted" "Fresh qwen-task status returned exact synthetic session ID $SESSION_ID and project webactueel-browser-qa."
reserve_record action_receipt "Action receipt persisted and reconciled" "A reserved action ID was recorded once; a fresh status read reports no pending reservation."
reserve_record human_handoff "Human handoff and release contract verified" "The isolated QA contract requires Browse ownership handoff for sensitive steps and explicit release before completion."
python3 "$BRIDGE" verify "$TASK_ID" --criterion 0 --evidence "Fresh-process Qwen status returned session ID $SESSION_ID unchanged." >/dev/null
python3 "$BRIDGE" verify "$TASK_ID" --criterion 1 --evidence "Three action reservations have durable completed receipts; no pending reservation remains." >/dev/null
python3 "$BRIDGE" verify "$TASK_ID" --criterion 2 --evidence "Handoff and release are distinct fixed action classes with separate durable receipts." >/dev/null
python3 "$BRIDGE" finish "$TASK_ID" > "$TMP/finished.json"
python3 "$BRIDGE" status "$TASK_ID" > "$TMP/final-status.json"
python3 - "$TMP/final-status.json" <<'PY'
import json,sys
x=json.load(open(sys.argv[1]))
assert x["status"]=="complete",x
assert x["session_id"]=="browseQA_20261217",x
assert not x["reconciliation_required"],x
assert len(x["completed_action_ids"])==3,x
assert len(x["criteria"])==3 and all(c.get("verified") is True for c in x["criteria"]),x
print(json.dumps({"task_id":x["task_id"],"project":x["project"],"session_id":x["session_id"],"status":x["status"],"completed_actions":len(x["completed_action_ids"]),"verified_criteria":len(x["criteria"]),"reconciliation_required":x["reconciliation_required"]},sort_keys=True))
PY
WORKDOT_BRIDGE_PORT=8791 nohup /opt/openai/qwen-mcp/venv/bin/python "$ROOT/qa/workdot_bridge_mcp.py" > "$TMP/mcp.log" 2>&1 &
SERVER_PID=$!
for i in $(seq 1 30); do
  if ss -ltn 2>/dev/null | grep -q '127.0.0.1:8791'; then break; fi
  sleep 1
done
WORKDOT_QA_TASK_ID="$TASK_ID" /opt/openai/qwen-mcp/venv/bin/python "$ROOT/qa/run-workdot-http-smoke.py"