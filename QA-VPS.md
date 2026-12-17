# Webactueel Browse cursor + Work/Dot QA (VPS)

This is an isolated QA checkout. It is not the production browser, the Windows MSI Chrome profile, or the live NovaCloud relay.

- GitHub repository: https://github.com/Yolol100/browse
- Branch: `qa/visible-cursor-typing-icon-20261217`
- VPS checkout: `/opt/webactueel-browser-cursor-qa`
- Built extension: `dist/`

## Included

### Visible browser control
- Smooth black pointer with blue halo in the active page.
- Blue click pulse and brief "Typing" indicator without exposing entered characters.
- Cursor glyph in the extension action icon while the agent owns a tab.
- Existing Browse tab groups, session catalog, session journal, recording, screenshots, file handoff and browser connection model remain intact.

### Work / Dot coordination
- `WORK-DOT-INTEGRATION.md` describes the integration contract.
- `qa/workdot_bridge.py` binds one Browse session ID to the existing durable Qwen task ledger.
- `qa/workdot_bridge_mcp.py` exposes eight MCP tools over Streamable HTTP for Work / Dot clients.
- The bridge reserves actions before work, records durable receipts after confirmed results, independently verifies acceptance criteria, and refuses to finish with pending actions.
- The bridge supports only fixed session-binding, action-receipt, human-handoff and session-release actions. It cannot control the browser.
- Browse MCP remains the browser executor; Qwen remains the task-state controller; Work / Cody / Dot remain orchestration clients.
- Deep Agents remains a bounded orchestration layer without shell, filesystem, browser or production-write tools.
- Project memory writes still require explicit approval. No page contents or credentials are copied into memory.
- No tunnel, public endpoint, API key or production service was enabled. The MCP server is started only for the local QA smoke and stopped automatically afterwards.

## Test commands

```sh
./scripts/qa-vps.sh
./qa/run-live-ledger-test.sh
```

The QA script installs pinned root and CLI dependencies, builds, type-checks, runs both Browse test suites, and tests the Python and MCP bridges.

The live ledger test creates one synthetic task in the existing local Qwen ledger under project `webactueel-browser-qa`, verifies a synthetic Browse session binding, three bounded action receipts, the human handoff/release contract, and completion. It then starts the MCP server on loopback only, verifies all eight tools over Streamable HTTP, and stops the server. It uses no public website, production data, external action or paid model API.

## Verified evidence

- Production extension build: passed.
- TypeScript type-check: passed.
- Root suite: 241 passed, 0 failed, 1,141 assertions.
- CLI suite: 799 passed, 6 skipped, 0 failed, 4,775 assertions.
- Work/Dot bridge unit tests: 10 passed.
- MCP facade unit tests: 4 passed.
- Live Qwen ledger: complete; 3 durable action receipts, 3/3 acceptance criteria, no pending reservation.
- Live MCP Streamable HTTP: passed; all 8 tools discovered, durable task status and receipts read back.
- Git whitespace validation: passed.

## Remaining integration verification

The isolated headless VPS did not start the unpacked Chrome extension service worker. Therefore the visible cursor overlay was not verified in a real desktop Chrome window. The extension build and automated suites pass, but that final graphical check still requires a desktop Chrome session with the unpacked extension loaded.

The MCP facade is implemented and tested, but has not been registered in a live ChatGPT Work / Dot client. It remains loopback-only; no public/tailnet route or persistent service has been enabled. This avoids exposing an unauthenticated MCP endpoint or changing the live environment without an explicit deployment target.