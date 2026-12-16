# Webactueel Browse cursor QA (VPS)

This is an isolated QA checkout. It is not the production browser, the Windows MSI Chrome profile, or the live NovaCloud relay.

- GitHub repository: https://github.com/Yolol100/browse
- Branch: `qa/visible-cursor-typing-icon-20261217`
- VPS checkout: `/opt/webactueel-browser-cursor-qa`
- Built extension: `dist/`
- Local browser fixture: `test/fixtures/visible-cursor.html`
- Browser profile directories under `.qa-test/` are disposable and must never be reused for personal accounts.

## Implemented in this QA branch

- Smooth black pointer with a blue halo in the active page.
- A short blue pulse when a click is dispatched.
- A short "Typing" indicator that does not expose entered characters.
- Cursor glyph in the extension action icon while the agent owns a tab; the regular icon is restored when it no longer owns the tab.
- Cursor updates are tied to CDP mouse/key events in the extension's debugger adapter.
- Existing tab-group behavior and the existing browser connection model are retained.

## Repeatable validation

Install the Bun runtime locally in this checkout and the OS zip utility if absent:

```sh
npm install --no-save bun@1.4.4
apt-get install -y zip
```

Then run:

```sh
./scripts/qa-vps.sh
```

The script builds the extension, type-checks TypeScript, and runs all 241 repository tests. It does not publish to the Chrome Web Store or deploy to a live browser.

## Isolation boundary

Do not point this build at a personal Chrome profile. For browser-level QA, use a disposable profile beneath `.qa-test/`, a local fixture served only on `127.0.0.1`, and a loopback-only DevTools port. Do not expose DevTools to the network. Do not add live video or screen streaming.

## Current evidence

- The production build completed successfully.
- TypeScript type-check completed successfully.
- The full repository test suite passed: 241 tests, 0 failures, 1,141 assertions.
- A graphical Chrome smoke run was attempted in an isolated VPS profile but could not complete because this VPS session hit Chrome process/thread startup limits. No production browser or live site was changed.
