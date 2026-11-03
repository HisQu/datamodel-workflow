# Connect your PC

The agent runs on your own PC, through the **DMW Connector**, with your own Claude Code or
Codex subscription. Its requests go out from your PC, not from the DMW server.

## Install and pair {#pair}

On the **Connect this PC** page, three steps lead you through it. Download the **DMW
Connector** app for your system there and install it; it installs for you alone, without
administrator rights. The app is not signed yet, so Windows or macOS warns the first time you
open it; the page says what to choose.

Then press **Open DMW Connector**. The app asks you to confirm this server. It then offers to
download Claude Code and Codex with the DMW Connector, one question each; **Download** is the first
choice, and one you already installed is not asked about
([Bundled or your own](/help/agents#included)). Your browser then opens a page where you press
**Approve pairing**.

> [!WARNING/Approve only your own code]
> Approve a pairing only if you started it yourself on your PC. Otherwise press **Deny**.

You do this once per PC. Each agent then has a card on the **Connect this PC** page that says
whether it is ready and connects it. Which agents you can use, and how to install one, is in
[Install an agent on your PC](/help/agents).

An API key is added the same way: an API route's card offers **Add a key on ‹PC›**, which opens
that PC's own page. You type the key there; DMW checks it with the provider, and it stays in that
PC's keychain, never on the DMW server.

What a DMW Connector does:

- It is a small program on a PC. Once it is paired with your account, DMW sends it work
  from Runs, and it runs AI agents on that PC.
- It works with the agent logins, subscriptions and API keys of the person who set it up
  on that PC, so any usage and cost falls on those.
- Logins and API keys stay on that PC. They never reach the DMW server in readable form.
- What an agent may do on the PC, such as reading folders or running programs, is set on
  that PC, never from the server.
- You can revoke a DMW Connector at any time under **Connect this PC**. It can then no longer
  connect.

## The app on your PC {#app}

The app runs in the background. Its icon in the tray or menu bar shows the DMW Connector's state:
green when it is ready, amber when it needs you, red after an error, grey when it is off. Its
menu shows the state, and links to your PC's page and its tool approvals.

When a new version is out, the app downloads it and tells you. It installs when you choose
**Install** in its menu, once the current turns end; a turn is never cut off. **Check for
updates now** looks at once.

## Your DMW Connectors {#list}

The account menu (your avatar) → **Connect this PC** lists your paired PCs and whether each is
online. Remove a PC you no longer use.

## Record LLM capabilities {#capabilities}

When an LLM’s context window is unknown, enter the token limit from the provider’s page
where you choose the LLM. It becomes a project setting after curator review.

A capability can be unknown until an agent, provider listing, probe or turn reports it.
Turns can run while it is unknown; DMW records what the agent or provider reports.
Your team can propose a capability correction for missing facts or its own assessment.
Corrections take precedence when matching a step to an LLM. Each Run records the correction
version it used.

## Tools on your PC {#tool-consent}

Some steps run a reviewed program, a tool, on the PC this Run runs on. The first time a tool version
runs on your PC, the DMW Connector asks you to approve it, on your PC's page or in a terminal.
Nobody else can approve it for you.

Each agent's **Tool approval** on your PC's page is one of that agent's own permission modes,
as Claude Code and Codex name them. Its turns run in that mode, and tools it runs follow it:
in a mode that never asks, they run without asking.

When you connect a Run, keep the permission profile `dmw_tools_only` unless you know you
need more: the agent may then use DMW's own tools and nothing else on your PC.
