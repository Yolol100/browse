#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
if [[ ! -x "$ROOT/node_modules/.bin/bun" ]]; then
  echo "Bun is missing. Run: npm install --no-save bun@1.4.4" >&2
  exit 2
fi
if ! command -v zip >/dev/null 2>&1; then
  echo "zip is required by the repository packaging tests. Install it before running QA." >&2
  exit 2
fi
export PATH="$ROOT/node_modules/.bin:$PATH"
bun install --frozen-lockfile
bun run build
bun run typecheck
bun test ./test
