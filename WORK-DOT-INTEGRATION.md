# Browse + ChatGPT Work / Dot integration (isolated QA)

## Purpose

Connect Browse's real browser-session lifecycle to the existing Webactueel Qwen task ledger without replacing either controller.

- **Browse MCP** remains the only browser executor: navigation, page inspection, input, screenshots, recording, tab groups and explicit human handoff.
- **Qwen Task Controller** remains the durable task source: acceptance criteria, action reservations, result receipts, budgets, stop state and project memory.
- **Work / Cody / Dot** are orchestration clients. They may coordinate approved tools, but must not bypass Browse session ownership or Qwen task reservations.
- **Deep Agents** stays a bounded orchestration experiment; it does not receive shell, filesystem, browser or production-write tools.
- No new tunnel, public route, credentials, or production service is enabled by this integration.

## Added QA bridge

`qa/workdot_bridge.py` is a deliberately narrow local adapter to `/usr/local/bin/qwen-task`.

It supports:
- Create a Qwen task bound to one validated Browse session ID.
- Read and resume that exact task from a fresh process.
- Reserve only four fixed action classes: session binding, action receipt, human handoff, and session release.
- Record results through the Qwen ledger's durable checkpoint operation.
- Verify each of the three acceptance criteria independently.
- Finish only when every criterion is verified and no action reservation is pending.
- Stop only the exact task ID.
- Reject secret-like evidence and arbitrary action names.

`qa/workdot_bridge_mcp.py` exposes eight narrowly scoped MCP tools over Streamable HTTP. It has no browser-control methods. Browser actions must be made through the existing Browse MCP session tools. The bridge records evidence from those calls; it never replays a pending or uncertain browser action.

## Human handoff contract

1. Work / Dot reads the Browse session and the Qwen task status.
2. Before a browser action, reserve the corresponding bounded action in Qwen.
3. Execute through Browse MCP using the current session identity and ownership epoch.
4. Record the action receipt in Qwen only after Browse confirms its result.
5. If the result is uncertain, stop and reconcile status. Do not repeat the action.
6. For login, passkey, OTP, payment or other sensitive interaction, Browse hands control to the human. The agent waits for the user's explicit continuation.
7. After the user resumes, read both ledgers again; then continue with a new reservation.
8. Release the Browse session and verify the Qwen acceptance criteria before marking the task complete.

## Memory

Browse's session catalog and journal preserve session identity and activity. Qwen project memory remains separately governed and requires explicit approval to write or delete. This adapter does not silently convert page contents, credentials, or chat history into memory.

## Test boundary

All code and integration tests run in this QA checkout:
`/opt/webactueel-browser-cursor-qa`

The real Qwen ledger test uses project `webactueel-browser-qa` and a synthetic session ID. It performs no browser navigation, external request, production write, paid API call, or tunnel activation.

## Repeatable tests

```sh
./scripts/qa-vps.sh
./qa/run-live-ledger-test.sh
```

The QA script installs pinned root and CLI dependencies, builds, type-checks and runs the full Browse suite plus Python and MCP bridge tests. The live-ledger script verifies the durable Qwen task lifecycle and the eight-tool MCP facade over loopback Streamable HTTP, then stops the server. It uses no public website, production data, external action or paid model API.