#!/bin/sh
# The fleet step of the agent-profile live checks: DMW's toolchain, the connector built from the
# job's checkout, then run.mjs. It stops itself after 25 minutes (rule: remote calls have deadlines).
# With DMW_LIVE_OWN_CODEX=<version> it runs the Codex scenarios once more with that Codex installed
# from npm as a person's own (`codex` from @openai/codex), beside the bundled one.
set -eu
out=${FLEET_OUT:?FLEET_OUT is not set}
sh scripts/fleet/install-toolchain.sh install > "$out/toolchain.log" 2>&1
eval "$(sh scripts/fleet/install-toolchain.sh env)"
cd connector
{ node --version; npm --version; } > "$out/node.log" 2>&1
timeout 600 npm ci --no-audit --no-fund > "$out/npm-ci.log" 2>&1
timeout 300 npm run build > "$out/build.log" 2>&1
status=0
timeout --kill-after=20 900 node scripts/live-checks/agent-profiles/run.mjs "$out/agent-profiles" "$@" > "$out/run.log" 2>&1 || status=$?
cat "$out/run.log"
if [ -n "${DMW_LIVE_OWN_CODEX:-}" ]; then
  own="$out/own-codex"
  timeout 300 npm install --prefix "$own" --no-audit --no-fund --no-save "@openai/codex@$DMW_LIVE_OWN_CODEX" > "$out/own-codex-install.log" 2>&1
  own_status=0
  DMW_LIVE_CODEX_PROGRAM="$own/node_modules/.bin/codex" timeout --kill-after=20 600 node scripts/live-checks/agent-profiles/run.mjs "$out/agent-profiles-own-codex" "$@" > "$out/run-own-codex.log" 2>&1 || own_status=$?
  cat "$out/run-own-codex.log"
  [ "$own_status" -eq 0 ] || status=$own_status
fi
exit "$status"
