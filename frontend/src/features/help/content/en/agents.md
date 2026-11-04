# Install an agent on your PC

The [DMW Connector](/help/glossary#connector) runs an [AI agent](/help/glossary#agent) on your PC for your Runs. It can use **Claude Code**, **Codex** and **OpenCode**.
To use DMW's AI features, you need a subscription with one of these providers and must have
it installed on your PC.
Alternatively, an administrator can give you the permission to use a
[server key](/help/server-keys).

## Bundled or your own {#included}

- Claude Code and Codex come with the DMW Connector. When you connect your PC, the DMW
  Connector app asks about each: what it is, how big its download is (a few hundred MB) and
  whether to download it with the DMW Connector (**Download**). **Download** is the first choice.
  If one is already installed on your PC, the app doesn't ask, and DMW uses yours.
- You can change this later, for each one on the PC's own page: on the **Connect this PC**
  page, press **Set up on ‹PC›** or **Sign in on ‹PC›** on the agent's card, and it opens on that PC (or there in the app's menu: **Agents › Set up agents on this PC…**). It shows both side by side:
  - Bundled: the version the DMW Connector was released and tested with. If you choose it,
    it is downloaded once; the page shows its size. It changes only with a DMW Connector
    update.
  - Your install: the Claude Code or Codex you installed yourself. The DMW Connector finds it
    and shows its version. It updates itself; what a newer version can do, DMW learns when it
    runs it.

  Press **Use** to switch. If you haven't chosen yet, the page has a
  **Download ‹agent› ‹version›** button. Claude Code needs a Claude Pro, Max, Team or Enterprise plan or a
  Console account; Codex signs in with ChatGPT.
- OpenCode you install yourself. The DMW Connector starts it as `opencode acp`. Its free
  LLMs run without an account; signing in gives you more.

The DMW Connector never installs, updates or signs in an agent by itself. It downloads a
bundled program only if you chose it: when connecting your PC, or on the PC's page.

## Official install pages {#install}

| Agent | Install page |
|---|---|
| Claude Code | [code.claude.com/docs/en/setup](https://code.claude.com/docs/en/setup) |
| Codex | [learn.chatgpt.com/docs/codex/cli](https://learn.chatgpt.com/docs/codex/cli) |
| OpenCode | [opencode.ai/download](https://opencode.ai/download) |

You need them for OpenCode, and for Claude Code or Codex only if you choose your own
install. On Windows, Claude Code works best with Git for Windows installed, which gives it
Git Bash.

## How DMW finds them {#discovery}

When the DMW Connector starts, and when its settings change, it asks each agent who it is,
without opening a session. It reports each one to DMW, and the **Connect this PC** page shows
a card per agent: **Ready**, **Sign-in needed**, **Not installed**, **Not working** or
**PC offline**.

OpenCode, and Claude Code or Codex with your own install, count as installed when their
program is on the PC's program path. After installing, press **Check again** on the PC's own
page.

Which LLMs an agent offers is what it showed in its most recent session on this PC.

## Sign an agent in for DMW {#sign-in}

Each agent keeps its DMW sign-in and its sessions on your PC in a profile of its own, apart
from your own sign-ins. Claude Code and Codex also leave your own settings out; OpenCode
still reads its global configuration from your user folder.

Sign each agent in once for DMW:

- on the **Connect this PC** page, with **Sign in on ‹PC›** on the agent's card: its page
  opens on that PC, and the card says if that didn't work; or
- in a terminal on the PC: `dmw-connector agents login claude-code` (or `codex`,
  `opencode`).

## Turn an agent off {#turn-off}

Every agent is on until you turn it off, on the PC's own page or in a terminal:
`dmw-connector agents disable opencode`. `dmw-connector agents list` shows which are on.
