---
name: verify
description: "DMW v2's verify recipe: the package checks against a disposable test MongoDB, the connector's API-key turns through the real pinned GTA, and one live Claude Code and one live Codex turn through the connector's ACP route with fictional data. Use for /verify before a commit, or to confirm a change works end to end."
---

# Verify (DMW v2)

Fictional data only. No real API key, no personal data, no server database (AGENTS.md).

<!-- DMW: helpers said /verify "isn't available to me" and skipped it (2026-10-20). -->
`just verify "<test paths>"` runs steps 1 and 2. A helper that can't run slash skills runs it.
It runs the live turns of step 2 first, right after the connector build, so a missing
configuration or login stops it within a minute, not after the checks.

## 1. Package checks

```sh
CHECK_WORKERS=2 just verify "tests/content/search tests/test_mongo_databases.py"
```

It runs every check of `just check` but the server suite, then the server tests at the given
paths (under `server/`) against a disposable MongoDB stack of their own:
`scripts/mongo_search.py run` starts mongod and mongot, the images `versions.toml` pins, with
data and index in memory, runs the tests with `DMW_TEST_MONGO_URL` set, and removes both
containers and their network on every exit. Name the tests your change can affect; without
paths no server test runs. The whole server suite runs only in `just gate`, which starts the
same stack for it. Never point tests at a database that merely answers on some port.

Those checks are the server's (ruff, format, mypy, import contracts), the web app's
(`api:generate` output must be current; typecheck, lint, tests, size, build), the
connector's (`npm run check`) and the converters'. Every one must pass.

<!-- DMW: builders fixed one failure per full rerun, four times in one package; two background runs hid a failing exit code behind a pipe or a trailing echo (2026-10-28). -->
To find every failure in one round, run `CHECK_WORKERS=2 just check-leaves`: each of those
checks once, past any failure, with each one's exit code and a table at the end. Fix them
all. A check that passed for this exact tree (HEAD and every file Git would commit) isn't run
again: `just check-leaves` and `just verify` skip it and say so (`--no-reuse` runs every
check they include), so run `just verify` right after a passing `just check-leaves`, not the
static checks a third
time. Both fail a run whose tree changed while it ran. A background run keeps the real exit code:
redirect to a log (`> log 2>&1`), with no pipe unless `set -o pipefail`, and nothing after
the command. `UV_NO_SYNC=1` guards the environments a server running from the shared checkout
uses; a package worktree doesn't need it, and the tool checks sync environments of their own.

The connector's checks include:

- `test/gta/gtaContract.test.ts`: `schema/gta/` equals what the pinned GTA exports
  (`npm run gta:generate` after changing `[gta] requirement`);
- `test/gta/gtaSidecar.test.ts` and `test/routes/apiTurnRoute.test.ts`: the real
  `gta serve --stdio` against a local fake OpenAI-compatible provider: start, crash and
  restart, a streamed turn with a tool call and cached tokens, an exhausted daily quota
  (`provider_insufficient_credits`), an output limit, a refused key;
- `scripts/check-provider-boundary.mjs`: no provider SDK or provider wire format outside
  `src/gta/` (ADR-0020).

GTA is installed once into `connector/node_modules/.cache/dmw-gta-test` (needs uv and SSH
access to `HisQu/GTA`; `git ls-remote git@github.com:HisQu/GTA.git`).

## 2. Live ACP turns (the agents logged in on this PC)

```sh
npm --prefix connector run build
node .claude/skills/verify/live_acp_turn.mjs connector claude-code .local/dmw/connector.toml
node .claude/skills/verify/live_acp_turn.mjs connector codex .local/dmw/connector.toml
```

The optional third argument loads the local connector settings, including per-agent
`env` / `env_passthrough` and the selected `CLAUDE_CONFIG_DIR`. Without it, the script
uses its fictional minimal configuration, with the user's own logins (`profile = "user"`).
`just verify` passes `.local/dmw/connector.toml`; a fresh checkout has none until
`just configure-local` writes it.

<!-- DMW: three package worktrees' live Claude Code turns ended as agent_unavailable: their own connector data has no logins (2026-10-28). -->
A dedicated profile's login lives in the connector data folder (`agent-profiles/<agent>`).
The script links that folder into its own temporary data folder; it never copies or writes
it. The folder is `just connector_data=<folder> verify` (default `DMW_CONNECTOR_DATA_DIRECTORY`), else
the shared checkout's `.local/dmw/connector-data`, the checkout on branch `v2`, so a package
worktree uses the logins made there. A missing configuration file or profile folder stops
the script before the turn, naming the fix; a profile without a valid login ends the turn
as `agent_unavailable`, with the same fix.

Each runs one turn through `AcpTurnRoute` against a local fictional MCP server with two
tools: `read_source_text`, and DMW's own `propose_change_set` exactly as `tools/list`
publishes it for a session that may change prompts (the script asks the server for it), whose
edits are a union. Pass: `outcome` `completed`, one read of `doc-1`, a first proposal that
matches the published schema (a `create` of a prompt), and an answer naming Sonstwo. An agent
that loses a union's branches guesses the edit and fails here (X-1, 29 Oct).
The script removes its data folder, unlinking the junction without following it; the agent
processes end with their isolated session.

## 3. With your own API key (optional, may be billed)

README.md, "Check an API key route with your key": two turns in one Thread, then the
second turn's cached-input figure.
