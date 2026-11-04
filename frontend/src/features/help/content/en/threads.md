# Runs

A **Run** is one piece of work, shown as a chat that is saved as you go: one execution of a
process schema, or work with the agent without process schema. Every edit, review and memory also runs in
a Run, so the Runs list is your inbox of what waits for you.

## Start a Run {#start}

Start one from a document, from a process schema (**Start a Run…**), or from **Runs**.
The Run view opens in preparation:

1. Pick a process schema, or work without process schema.
2. Check the inputs, such as the document or the label list.
3. Press **Start**.

DMW's own project can only be read for now, so nothing starts there: start your work in one of
your projects.

**Start** creates the Run. LLM calls can incur costs when an agent runs.

The content version selects the process schemas, prompts and data model used by the Run.
The newest is selected by default.

## Run options {#options}

- **Runs on: ‹PC›**: sets which PC runs the agent.
- **Run graph**: opens the Run as a graph.
- **Fork**: copies the Run up to this step. The copy runs on your PC.
- **Create a process schema from this Run**: makes a new process schema from this Run.
- **Hand off…**: offers other people to let the Run run on their PC, or to run a fork from
  this step on their PC.

## Connect {#go-live}

A new Run is **not connected**: people can read and write, but no agent runs. Your own Run
connects by itself on the DMW Connector and agent you used last, or on your only ready one.
Otherwise **Choose where it runs…** lets you choose the DMW Connector and a permission
profile, then **Connect**; **Runs with** names the agent (Claude Code or Codex) and LLM, and **Choose** picks
one while none is chosen. The Run now runs on your PC: your DMW Connector runs the agent for
everyone in this Run.

When you go offline, the Run is not connected again. Others can still read it and fork it.

> [!NOTE/When a capability is unknown]
> DMW may say that nobody has said whether this LLM can do something, such as how much
> text it reads at once. The turns run anyway. If your team knows, press
> **Assert … for this project…** and state it in a capability correction; a curator reviews it
> like any change. A Run keeps the versions it started with, so a new Run uses it.

## Steps and your review {#steps}

A process schema's [steps](/help/glossary#step) run in order. Each tool the agent uses shows as a
line, and its result lists what it produced.

Read the agent's work at each person step, add a comment if the team should know
something, and confirm. You never have to follow the process schema: write freely, **Skip** a
step, or **Run again from…**.

What you confirm becomes a change set, a proposal that is [reviewed](/help/reviews) before
it counts.

## Work with the agent {#messages}

The message box at the bottom is for the agent: every message is a request to it. Type **@**
to insert a document, artifact, tool or one of your memories, and **/** for a skill or
prompt. People take part through the process schema's person steps, not in the chat.

In a Run that runs on someone else's PC, your message waits until you choose **Run on your PC**; it
then runs on your own agent.

Below each answer, **Details** shows the LLM, its usage and cost where the provider
reports them.

## Conflicts {#conflicts}

The changes in a Run's change set can conflict with the existing data model, for example
two classes with the same name, or deleting [items](/help/glossary#item) that other items
refer to.

DMW checks for conflicts after each step and reports them as a reply. How to deal with them
is then decided in the Run.

## Fork and hand off {#fork}

- **Fork** copies a Run up to a chosen Run entry, so you can continue on your own: with other
  steps, or on the newest content and process schema versions. Nothing reruns by itself; you choose
  which steps run again. The original stays as it is.
- **More → Hand off…** passes the Run to a colleague: choose **Let it run on their PC**, so the
  agent runs there, or offer them a fork of their own.
