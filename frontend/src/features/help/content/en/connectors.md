# Connect your PC

The agent runs on your own PC, through DMW's **connector**, with your own Claude Code or
Codex subscription. Its requests go out from your PC, not from the DMW server.

## Install and pair {#pair}

Install the connector once; your administrator or the setup guide helps. When it starts, it
shows a code, and your browser opens a page with the same code. Check that the codes match,
then press **Approve pairing**.

> [!WARNING/Approve only your own code]
> Approve a pairing only if you started it yourself on your PC. Otherwise press **Deny**.

You do this once per PC. On the **Connectors** page, **Set up my PC** leads you through it,
and each agent has a card that says whether it is ready and connects it. Which agents you
can use, and how to install one, is in [Install an agent on your PC](/help/agents).

What a connector does:

- It is a small program on a PC. Once it is paired with your account, DMW sends it work
  from Threads, and it runs AI agents on that PC.
- It works with the agent logins, subscriptions and API keys of the person who set it up
  on that PC, so any usage and cost falls on those.
- Logins and API keys stay on that PC. They never reach the DMW server in readable form.
- What an agent may do on the PC, such as reading folders or running programs, is set on
  that PC, never from the server.
- You can revoke a connector at any time under **Connectors**. It can then no longer
  connect.

## Your connectors {#list}

The account menu (your avatar) → **Connectors** lists your paired PCs and whether each is
online. Remove a PC you no longer use.

## Tools on your PC {#tool-consent}

Some steps run a reviewed program, a tool, on the host's PC. The first time a tool version
runs on your PC, the connector asks you to approve it in a terminal. Nobody else can approve
it for you.

When you put a Thread live, keep the permission profile `dmw_tools_only` unless you know you
need more: the agent may then use DMW's own tools and nothing else on your PC.
