# Connect your own PC

The [agent](/help/glossary#agent) runs on your own PC, through the
[DMW Connector](/help/glossary#connector), with your own Claude Code or Codex
subscription. Its requests go out from your PC, not from the DMW server.

## Install and pair {#pair}

For DMW to send requests to the agents through your PC, you first connect DMW to
your PC.

To do so, open the **Connect this PC** page: click your profile picture at the top right of
the menu bar, then **Connect this PC**.

Then download the **DMW Connector** app for your system and install it:

**Windows:**
Download the DMW Connector app by clicking **Other systems: Windows**, then install it by
double-clicking the downloaded file. The app is not signed yet, so you get a warning the
first time you open it.

**macOS and Linux:**
Copy the command with **Copy command**. Paste it into a terminal on this PC (on a Mac, the Terminal app). It installs the DMW Connector for you alone, without administrator rights, and starts it whenever you sign in.

Then choose **Open DMW Connector**. The app asks whether you confirm this server. It then
offers to download Claude Code and Codex with the DMW Connector, one question each;
**Download** is the first choice, and it does not ask about one you have already installed
([Bundled or your own](/help/agents#included)). Your browser then opens a page
where you choose **Approve pairing**.

> [!WARNING/Approve only your own code]
> Approve a pairing only if you started it yourself on your PC.
> Otherwise choose **Deny**.

You need to do this once per PC. After that, each agent has a card on the **Connect this PC** page
that says whether it is ready and connects it. Which agents you can use and
how to install one is in [Install an agent on your PC](/help/agents).

You add an API key the same way: an API route's card offers **Add a key on ‹PC›**. This opens that PC's own page. You enter the key there; DMW checks
it with the provider, and it stays in that PC's keychain, never on the DMW server.

What a DMW Connector does:

- It is a small program on a PC. Once it is paired with your account,
  DMW sends it work from Runs, and it runs AI agents on that PC.
- It works with the agent logins, subscriptions and API keys of the person who
  set it up on that PC, so usage and cost fall there.
- Logins and API keys stay on that PC. They never reach the DMW server in
  readable form.
- What an agent may do on the PC, such as reading folders or running programs, is set on
  that PC, never by the server.
- You can revoke a DMW Connector at any time under **Connect this PC**. It can then
  no longer connect.

## The app on your PC {#app}

The app runs in the background. Its icon in the notification area or menu bar shows the
DMW Connector's state: green when it is ready, yellow when it needs you, red after an
error, grey when it is off. Its menu shows the state and leads to your PC's page and
to the tool approval page.

When a new version is out, the app downloads it and tells you. It is installed
when you choose **Install** in the menu, as soon as the running turns end; a turn is never
cut off. **Check for updates now** looks right away.

## Your DMW Connectors {#list}

The account menu (your avatar) → **Connect this PC** lists your paired PCs and whether each is
online. Remove a PC you no longer use.

## Record LLM capabilities {#capabilities}

If an LLM's context window is unknown, enter the token limit from the provider's page
when you choose the LLM. After curation it becomes a project setting.

A capability can stay unknown until an agent, the provider's LLM list, a
test or a turn reports it. Turns can run even then; DMW records what the
agent or provider states. Your team can propose a capability correction for missing facts
or its own assessments. Corrections take precedence when an LLM is assigned to
a step. Each Run records the correction version it used.

## Tools on your PC {#tool-consent}

Some steps run an approved program, a tool, on the PC the Run runs on. When
a tool version runs on your PC for the first time, your PC's setting **New tool versions**
decides whether you are asked. It sits on your PC's card under **Connect this PC**: with
**Automatic** the version runs; with **Ask in the app** the Run asks you first. Nobody else can
answer for you.

Each agent's **Agent permission mode**, on the connector's page **DMW on this PC**, is a
separate setting: one of the agent's own permission modes, as Claude Code and Codex name them.
Its turns run in that mode. While New tool versions asks in the app, tools the agent runs
follow that mode too: in a mode that never asks, they run without asking.

When you connect a Run, keep the permission profile `dmw_tools_only` unless
you are sure you need more: the agent may then use only DMW's tools and
nothing else on your PC.
