# Process schemas

A **process schema** is a saved, versioned sequence of steps for a task,
such as "annotate a document, then let a person look through the changes". The **Process schemas** menu
lists the project's process schemas and the items they are made of: steps, prompts,
tools, skills, artifacts and label lists.

When you want to work through the steps of a process schema, you can instantiate it in a
Run.

## Instantiate a process schema {#run}

**Start a Run…** opens the Run view in preparation, with this process schema
chosen. See [Start a Run](/help/threads#start).

## Edit process schemas {#edit}

**Edit** on a step or a whole process schema opens an editor Run:
in its first step you edit the schema; in the second step a curator looks through the
change you made in review, and it is saved as a new version of the schema
or rejected.
DMW also keeps the older versions of process schemas.

When a process schema changes, active Runs based on it keep using the
older version. New Runs, or forks of active Runs, use the new version.

### Choose item versions {#item-versions}

A pinned item keeps its version until you choose another. A floating
item uses the new version after merge.

### Write a skill or artifact {#skills-artifacts}

Steps offer skills to their agent. The agent loads a skill when its
description fits the task. Skill curators look through its instructions in review before agents
use them. Skills can include approved tools and artifacts.

Artifacts are files such as glossaries, checklists and guidelines that steps and skills
read. Each merge makes a fixed version; Runs record which one they used.

## Save a Run's steps as a process schema {#save-as-workflow}

When you have found a good way of working in a Run, you can save the steps of that
Run as a new process schema, to repeat them in future Runs.
To do so, choose **More → Create a process schema from this Run** in the Run view.
Name the process schema, take out what does not belong, choose when each
step starts, and choose **Propose the process schema**. It goes to review.

Under a step you see the short values it was given in the Run. Tick one to keep it as the
default of the new process schema; everyone who can read the project then sees it. What you
don't tick is not copied: the new process schema asks for it, uses the step's own default, or
leaves an optional input empty.

## Batches {#batches}

When a particular process schema leads to exactly the results you expect, you can
start a batch with it, to apply it efficiently to a large number of documents.
A single Run is made for each document, and it appears in your **Runs** menu.

Ideally, process schemas you want to use for batches should have as
few steps that need human input as possible.
