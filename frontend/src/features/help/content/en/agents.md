# Install an agent on your PC

DMW's connector runs an AI agent on your PC for your Threads. It can use **Claude Code**,
**Codex** and **OpenCode**. You need one of them, with an account or subscription for it.

## What comes with the connector {#included}

- **Claude Code and Codex come with the connector.** Its adapters for them bring the agents'
  own programs, so there is nothing else to install. Claude Code needs a Claude Pro, Max,
  Team or Enterprise plan, or a Console account; Codex signs in with ChatGPT.
- **OpenCode you install yourself.** The connector starts it as `opencode acp`. It runs its
  free models without an account; sign in for more.

The connector never downloads, installs, updates or signs in an agent by itself.

## Official install pages {#install}

| Agent | Install page |
|---|---|
| Claude Code | [code.claude.com/docs/en/setup](https://code.claude.com/docs/en/setup) |
| Codex | [learn.chatgpt.com/docs/codex/cli](https://learn.chatgpt.com/docs/codex/cli) |
| OpenCode | [opencode.ai/download](https://opencode.ai/download) |

You need these for OpenCode, and for Claude Code or Codex only if you also use them outside
DMW. On Windows, Claude Code works best with Git for Windows installed, which gives it Git
Bash.

## How DMW finds them {#discovery}

When the connector starts, and when its settings change, it asks each agent who it is,
without opening a session. It reports each one to DMW, and the **Connectors** page shows a
card per agent: **Ready**, **Sign-in needed**, **Not installed**, **Not working** or
**PC offline**.

OpenCode counts as installed when the `opencode` program is on the PC's program path. After
installing it, start the connector again.

Which models an agent offers is what it showed in its most recent session on that PC.

## Sign an agent in for DMW {#sign-in}

Each agent keeps its DMW login and sessions in a profile of its own on your PC, apart from
your own logins. Claude Code and Codex also leave your own settings out; OpenCode still reads
its global configuration from your user folder.

Sign each agent in once for DMW:

- on the **Connectors** page, press **Sign in on this PC** on the agent's card; or
- in a terminal on the PC: `dmw-connector agents login claude-code` (or `codex`,
  `opencode`).

## Turn an agent off {#turn-off}

Every agent is on unless you turn it off, on the PC's own page or in a terminal:
`dmw-connector agents disable opencode`. `dmw-connector agents list` shows which are on.
