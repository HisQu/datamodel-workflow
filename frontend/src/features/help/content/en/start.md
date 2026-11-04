# Welcome to DMW

DMW helps a team turn a stack of historical documents into a data model and data you can
query. You read the sources, an AI agent does the tedious parts, and people review every
change before it counts.

1. **Documents** come into a project as a corpus. Every document has a fixed version.
2. **Runs** are where work happens: you and an agent work through documents, step by
   step, in a chat that is saved as you go.
3. **Nothing changes directly.** What the agent or a colleague proposes is collected in a
   change set and reviewed in a Run. Only a merge makes it a new version.
4. **Process schemas** keep good ways of working, so the next Run, or a batch of a thousand
   documents, follows them.
5. **The data model and the data** grow from the merged changes; accepted data is published in data releases
   and downloaded.

## Main parts of DMW {#components}

- **Projects** hold a corpus and are used to create process schemas or to carry out single
  Runs. A project's members can be given roles with different permissions.
- **Process schemas** are step-by-step instructions to work through to complete a task.
- **Runs** carry out a process schema on selected data. The changes they make to the data
  model and the corpus are only merged once you have explicitly accepted them.
- The **corpus** is the stack of documents you add to the project. The information you build
  a data model with is extracted from it.
- You build and improve the **data model** through Runs. DMW records the Runs and the process
  schemas behind them and adds them, with your changes, to the data model.
- **Agents** help you carry out Runs. Requests to the agents go out from your own PC, not
  from the DMW server. So you need your own subscription, for example to Claude Code or Codex,
  and must connect your PC through the DMW Connector before you can use the agent features.
  Alternatively, an administrator can give you permission to use a
  [server key](/help/server-keys).

## Your first steps {#first-steps}

1. Sign in, and [choose your project](/help/projects#choose).
2. [Import a few documents](/help/import) if you need to.
3. [Install agents on your PC](/help/agents) if you haven't yet.
4. [Connect your PC](/help/connectors) to an AI model of your choice.
5. [Start a Run](/help/threads#start) on a document and [connect it](/help/threads#go-live).
6. Check the agent's work, then [review the change set](/help/reviews).

## What you need {#before-you-start}

- An account on your team's DMW, or an invitation from an administrator.
- For the agent: the DMW Connector on your PC, and a Claude Code or Codex subscription you
  are logged in to. You can read, review and merge without it.
- A project to work in. To try DMW alone, an empty project and a few text files are enough.

## Using this help {#using-help}

**?** in the top bar opens a short menu: **Help on this page** opens the article for the
page you are on; **Guide** opens this start page; **Glossary** explains DMW's words.

Help opens in its own tab, beside the app, unless you turn that off in
[Personal preferences](/help/profile#preferences). It follows the app's language and theme,
also when you change them in another tab. Press **?** in the help to close it and go back.
Press **/** to search.

> [!TIP/Report a problem]
> If a page looks different from what the help says, trust the page and tell the team:
> **?** → **Report a problem…**.
