# Welcome to the Datamodel Workflow (DMW)

The **Datamodel Workflow** supports the systematic extraction of information
from serial sources.
Based on the corpus, DMW lets you build an ontology and make statements about the
domain the user defines.

How the extractions proceed is defined by **process schemas**: saved, versioned
sequences of steps for different tasks.
Each of these steps solves one subtask, which, depending on the task, takes input from
users, calls a tool DMW offers, or calls an AI agent.

To work on documents from the corpus, these process schemas are instantiated as single
**Runs** and then worked through step by step.
Should a Run need to depart from the steps the process schema sets out, that is possible
at any time.
These changed sequences of steps can then be saved as a new process schema
and used as a template for future Runs. DMW stores the
documentation of every extraction together with the extracted information, to make
every step traceable and reproducible, like a lab notebook.

Changes that come out of Runs are validated in the last step by a curator and then
added to the **data model**.

Process schemas that reliably produce the changes you want to the data model can be
instantiated as a **batch**, to work on large numbers of documents at the same time and
efficiently.

## Main parts of DMW {#components}

- **Projects** hold a corpus and are used
   to create process schemas or to carry out single Runs.
   A project's members can be given roles with different permissions.
- **Process schemas** are step-by-step instructions that are worked through
   to complete a task.
- **Runs** carry out a given process schema on selected
   data. The changes they make to the data model and
   the corpus are only merged once you have
   explicitly accepted them.
- The **corpus** is the stack of documents you add to the
   project. The information you build a data model with
   is extracted from it.
- You build and improve the **data model** through Runs.
   DMW documents the Runs and the process schemas behind them
   and adds them, with your changes, to the data model.
- **Agents** help you carry out the Runs. The
   requests to the agents don't go out from the DMW server but from
   your own PC. So you need your own subscription,
   for example to Claude Code or Codex, and must connect your PC through
   the DMW Connector before you can use the agent features.
   Alternatively, an administrator can give you
   permission to use a [server key](/help/server-keys).

## Your first steps {#first-steps}

1. Sign in and [choose your project](/help/projects#choose).
2. [Import a few documents](/help/import) if you need to.
3. [Install agents on your PC](/help/agents) if you haven't done so yet.
4. [Connect your PC](/help/connectors) to an AI model of your choice.
5. [Start a Run](/help/threads#start) on a document and
   [connect it](/help/threads#go-live).
6. Look through the agent's work, and then [the change set in review](/help/reviews).

## What you need {#before-you-start}

- An account on your team's DMW, or an invitation from an
  administrator.
- For the agent: the DMW Connector on your PC, and a subscription to Claude Code or
  Codex that you are signed in to. You can read, look through in review and merge without it.
- A project. To try DMW on your own, an empty project and a few
  text files are enough.

## Using this help {#using-help}

**?** on the right of the top bar opens a short menu: **Help on this page** opens the
help article for the current page, **Guide** opens the help's start page,
**Glossary** explains DMW's terms.

The help opens in its own tab beside the app, unless you turn that off in
[Personal preferences](/help/profile#preferences). It follows the app's language and
theme, even when you change them in another tab. **?** in the help closes it and
brings you back. **/** jumps to the search.

> [!TIP/Report a problem]
> If a page looks different from what the help says, the page is right. Tell the team:
> **?** → **Report a problem…**.
