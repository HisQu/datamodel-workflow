# Process schemas

A **process schema** is a saved, versioned sequence of steps for a task, such as "annotate a
document, then let a person check the marks". **Process schemas** lists the project's process schemas
and the items they are made of: steps, prompts, tools, skills, artifacts and label lists.

## Read a process schema {#read}

Open a process schema to see it as a graph. Steps run left to right; dashed lines bring in inputs,
such as an annotation guideline or a label list.

Each card is a step, its kind written above its name. The [Step glossary entry](/help/glossary#step)
explains each kind.

**Expand all inputs** opens the inputs; **List** shows the same as text. How much each card
shows is your choice in the graph's toolbar or in [Personal preferences](/help/profile#preferences).

## Start a Run {#run}

**Start a Run…** opens the Run view in preparation with this process schema chosen. See
[Start a Run](/help/threads#start).

## Change or add an item {#edit}

**Edit** on a step, prompt, artifact, skill, label list or process schema opens a small Run
whose first step is the editor. Saving answers that step; the change is then reviewed in the
same Run.

**New …** opens the Run view in preparation with the process schemas that make that kind of
item, by agent or by hand.

Runs that already run keep the versions they started with. New Runs and forks use the
new version.

To use a new step, add it in the process schema graph’s **Edit** mode. Both changes can go in
the same change set. An artifact’s curators review it like any other item.

### Choose item versions {#item-versions}

A pinned item keeps its version until you choose another. A floating item uses the new
version after merge.

### Write a skill or artifact {#skills-artifacts}

Steps offer skills to their agent. The agent loads a skill when its description fits the
task. Skill curators review its instructions before agents use them. Skills can include
reviewed tools and artifacts.

Artifacts are files such as glossaries, checklists and guidelines that steps and skills
read. Each merge makes a fixed version; Runs record which version they used.

## Write competency questions {#competency-questions}

A competency question says what the finished data must answer, with a query that tests it.
Start a Run with **Draft competency questions** and say, in your own words, what you want
to know. The agent writes each question with its query and proposes them as one change set.
DMW then runs the checks: a question that finds no answer shows a gap in the data model or
the data.

## Create a process schema from a Run {#save-as-workflow}

When a Run found a good way of working, keep it: **More → Create a process schema from this Run** lists the
Run's steps and replies. Name the process schema, untick what should not be part of it, choose
when each step starts, and press **Propose the process schema**. It goes to review.

## Improve the process {#improve}

To change how your team works, start a Run with **Improve this process** and describe the
change: a step to add, a prompt to sharpen, a new process schema from existing steps. The process
assistant proposes the edits as a change set; in the same Run the checks run, and curators
review and merge it.
