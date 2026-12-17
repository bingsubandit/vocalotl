#!/usr/bin/env bash
# Regenerates the native/browser parity inputs and the native reference (golden.json). Run from anywhere after
# `(cd crates/dsp && cargo build --release --target wasm32-unknown-unknown)` and `npm run prepare-data`.
set -euo pipefail
root="$(cd "$(dirname "$0")/../.." && pwd)"
fx="$root/app/tests/fixtures"
(cd "$root/app" && UPDATE_PARITY=1 npx vitest run src/lib/parity.test.ts)
(cd "$root/crates/dsp" && cargo run --release --quiet --example parity_dump -- \
  "$fx/fixture.wav" "$fx/parity/request.json" "$fx/parity/quality.json" > "$fx/parity/golden.json")
ls -l "$fx/parity"
