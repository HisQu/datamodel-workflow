# Runs

A **Run** is a piece of work that is carried out step by step.
For it, you first choose a [process schema](/help/glossary#workflow) that sets out the individual steps.
Once the Run has started, you can change its steps at any time if needed
(departing from the process schema it uses).

Each Run is shown in the **Runs** menu as a chat that shows its
status.

## Start a new Run {#start}

Ways to start a Run:
- In a document: **Start a Run with this document**
- In the **Process schemas** menu: start a Run that uses the chosen process schema (**Start a Run…**)
- In the **Runs** menu: **New run**

Then choose a process schema that fits your task.

You can also choose **Without process schema** to work with an agent without a
process schema. You can still add runnable steps to this Run later.

Choose **Start** to begin the Run.

DMW's own project can only be read for now, so nothing starts there: start
your work in one of your projects.

**Start** creates the Run. LLM calls can incur costs when an agent runs.

The content version sets the Run's process schemas, prompts and data model.
The newest is chosen by default.

## Run options {#options}

- **Runs on: ‹PC›**: sets which PC runs the agent.
- **Run graph**: opens the Run in the graph view.
- **Fork**: makes a copy of the Run up to this step. The copy of the Run
  runs on your PC.
- **Create a process schema from this Run**: makes a new process schema based on this Run.
- **Hand off…**: offers other people to let the Run run on their PC
  or to run a fork from this step on their PC.

## Connect {#go-live}

A new Run is **Not connected**: people can read and write, but no agent
runs. Your own Run connects by itself, on the DMW Connector and with the agent you
used last, or on your only ready one. Otherwise, under **Choose where
it runs…**, choose the DMW Connector and a permission profile, then **Connect**; **Runs with** names
the agent (Claude Code or Codex) and the LLM, and **Choose** picks one while none
is chosen. The Run now runs on your PC: your DMW Connector runs the agent for everyone
in this Run.

If you go offline, the Run is not connected again. Others can still read it and
fork it.

> [!NOTE/When a capability is unknown]
> DMW may say that nobody has said whether this LLM can do something, such as how much
> text it reads at once. The turns run anyway. If your team knows, choose
> **Assert … for this project…** and record it in a capability correction;
> curators review it like any change. A Run keeps the versions it
> started with; a new Run uses the statement.

## Steps in a Run {#steps}

Choosing the process schema before a Run starts sets out a first list
of the steps that must be carried out to reach the Run's goal.

If the need arises during the Run, you can adjust the steps flexibly at any
time.

The changes to the data model, the corpus or process schemas that you work out during a Run
are saved by DMW and [reviewed](/help/reviews) by the curators in a review step
before they are adopted.

## Work with the agent {#messages}

You can talk to the agent at any time with the message box at the bottom of the Run view.
Type **@** to insert a document, an artifact, a tool or one of your memories,
and **/** for a skill or prompt, or use **Add…**.

In a Run that runs on someone else's PC, your message waits until you
choose **Run on your PC**; it then runs on your own agent.

Below each answer, **Details** shows the LLM, its usage and the cost, where the
provider reports them.

## Conflicts {#conflicts}

Changes in a Run's change set can lead to conflicts in the existing data model.
Possible conflicts include, for example, duplicate class names
or deleting [items](/help/glossary#item) that other items refer to.

After each step, DMW automatically checks whether conflicts arise and returns them
as a reply. How to deal with the conflicts is then decided within the
Run.

## Fork and hand off {#fork}

- **Fork** copies a Run up to a chosen Run entry, so you can continue on your own:
  with other steps, or on the newest content and process schema versions.
  Nothing reruns by itself; you choose which steps run again. The
  original stays as it is.
- **Hand off…** passes the Run to a colleague: choose
  **Let it run on their PC**, so the agent runs there, or offer a fork of their own.
