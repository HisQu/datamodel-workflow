#!/bin/sh
# The fleet step of the agent-profile live checks: DMW's toolchain, the connector built from the
# job's checkout, then run.mjs. It stops itself after 25 minutes (rule: remote calls have deadlines).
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
exit "$status"
