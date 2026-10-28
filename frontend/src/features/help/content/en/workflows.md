# Workflows

A **Workflow** is a saved, versioned sequence of steps for a task, such as "annotate a
document, then let a person check the marks". **Workflows** lists the project's Workflows
and the items they are made of: steps, prompts, tools, skills, artifacts and label lists.

## Read a Workflow {#read}

Open a Workflow to see it as a graph. Steps run left to right; dashed lines bring in inputs,
such as an annotation guideline or a label list.

Each card is a step, its kind written above its name:

- an **agent step** gives the agent a task;
- a **person step** asks someone to answer, check or decide;
- a **tool step** runs one reviewed program, with no agent.

**Expand all inputs** opens the inputs; **List** shows the same as text. How much each card
shows is your choice in the graph's toolbar or in [Personal preferences](/help/profile#preferences).

## Run a Workflow {#run}

**Run this Workflow…** opens the Thread view in preparation with this Workflow chosen. See
[Start a Thread](/help/threads#start).

## Change or add an item {#edit}

**Edit** on a step, prompt, artifact, skill, label list or Workflow opens a small Thread
whose first step is the editor. Saving answers that step; the change is then reviewed in the
same Thread.

**New …** opens the Thread view in preparation with the Workflows that make that kind of
item, by agent or by hand.

Threads that already run keep the versions they started with. New Threads and forks use the
new version.

A new step runs only once a Workflow places it, in the graph's Edit mode; that change can go
into the same change set. A Workflow or step that pins a version of an item keeps it until it
pins the new one; one that floats reads the new version once it is merged. An artifact's
curators review it like any other item.

## Write competency questions {#competency-questions}

A competency question says what the finished data must answer, with a query that tests it.
Start a Thread with **Draft competency questions** and say, in your own words, what you want
to know. The agent writes each question with its query and proposes them as one change set.
DMW then runs the checks: a question that finds no answer shows a gap in the data model or
the data.

## Save a Thread as a Workflow {#save-as-workflow}

When a Thread found a good way of working, keep it: **More → Save as Workflow** lists the
Thread's steps and replies. Name the Workflow, untick what should not be part of it, choose
when each step starts, and press **Propose Workflow**. It goes to review.

## Improve the process {#improve}

To change how your team works, start a Thread with **Improve this process** and describe the
change: a step to add, a prompt to sharpen, a new Workflow from existing steps. The process
assistant proposes the edits as a change set for review.
