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

A disposable MongoDB answers on `127.0.0.1:27018`; start your own on a free port if it
does not, and remove it afterwards. Use bounded, labelled disposable containers. Like
`just gate`, keep its data in memory (`--tmpfs`): on a Docker Desktop disk every index
build waits for fsync, which makes the MongoDB tests many times slower.

```sh
docker run --rm -d --name dmw-verify-mongo --label dmw.owner=verify --memory 1g --cpus 1 --tmpfs /data/db --tmpfs /data/configdb -p 127.0.0.1:27018:27017 \n  mongo:9.0.4@sha256:dc28ed5a9d0fc616903c3f463bb1e53b92b49f441721b91926e87d90bf957ce8
# In a finally block or EXIT trap, including when checks fail:
docker rm -f -v dmw-verify-mongo
```

```sh
export DMW_TEST_MONGO_URL=mongodb://127.0.0.1:27018
just check
```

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
