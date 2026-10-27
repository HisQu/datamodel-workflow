---
name: verify
description: "DMW v2's verify recipe: the package checks against a disposable test MongoDB, the connector's API-key turns through the real pinned GTA, and one live Claude Code and one live Codex turn through the connector's ACP route with fictional data. Use for /verify before a commit, or to confirm a change works end to end."
---

# Verify (DMW v2)

Fictional data only. No real API key, no personal data, no server database (AGENTS.md).

<!-- DMW: helpers said /verify "isn't available to me" and skipped it (2026-10-20). -->
`just verify` runs steps 1 and 2 and fails without `DMW_TEST_MONGO_URL`. A helper that
can't run slash skills runs it.

## 1. Package checks

Start a disposable MongoDB that your task owns, and point the checks at it. A database
that merely answers on some port is not yours: never reuse one. It is the stack `just gate`
starts: mongod as a single-node replica set with MongoDB Search's mongot beside it, the
images `versions.toml` pins, on their own network, with data and index in memory (on a
Docker Desktop disk every index build waits for fsync, which makes the MongoDB tests many
times slower). Docker picks mongod's loopback port; mongot gets none. Without mongot the
search tests skip, and a skipped `mongo_integration` test fails the gate.

```sh
name="dmw-verify-<your task>"
trap 'python scripts/mongo_search.py down "$name"' EXIT  # removes exactly its two containers and network
export "$(python scripts/mongo_search.py up "$name" --owner "<your task>")"  # DMW_TEST_MONGO_URL=...
just check
```

`up` gives mongod and mongot 1 GiB each and one CPU by default (`--memory`,
`--mongot-memory`, `--cpus`); mongot takes up to a minute to report SERVING on a busy PC.
On a failed start it removes what it made and says why.

`just check` runs the server (ruff, format, mypy, import contracts, pytest), the web app
(`api:generate` output must be current; typecheck, lint, tests, size, build), the
connector (`npm run check`) and the converters. Every one must pass.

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
uses its fictional minimal configuration.

Each runs one turn through `AcpTurnRoute` with the user's own login (`profile = "user"`),
against a local fictional MCP server with one tool. Pass: `outcome` `completed`,
`mcp_tool_calls` `["doc-1"]`, an answer naming Sonstwo. The script removes its data
folder; the agent processes end with their isolated session.

## 3. With your own API key (optional, may be billed)

README.md, "Check an API key route with your key": two turns in one Thread, then the
second turn's cached-input figure.
