# Process schemas

A **process schema** is a saved, versioned sequence of steps for a task, such as "annotate a
document, then let a person check the marks". **Process schemas** lists the project's process schemas
and the items they are made of: steps, prompts, tools, skills, artifacts and label lists.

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

## Create a process schema from a Run {#save-as-workflow}

When a Run found a good way of working, keep it: **More → Create a process schema from this Run** lists the
Run's steps and replies. Name the process schema, untick what should not be part of it, choose
when each step starts, and press **Propose the process schema**. It goes to review.

## Batches {#batches}

When a process schema gives exactly the results you expect, you can start a batch with it to
apply it to many documents at once. Each document gets a Run of its own, which shows under
**Runs**. How to do it is in [Run on many documents](/help/batches).

Process schemas you want to run as a batch work best with as few steps that need a person as
possible.
