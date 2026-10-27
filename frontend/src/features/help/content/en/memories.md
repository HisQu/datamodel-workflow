# Memories

A **memory** is a short note that agents read in later Threads, so they know what the team
has learned: a convention, a pitfall, a decision. Each memory points to the passages it
comes from.

## Project and personal memories {#scopes}

- A **project memory** steers every member's agents in the project.
- A **personal memory** steers only your own agents, and only you see it.

## Keep a memory {#keep}

Select text in a Thread, then choose **Keep as memory**. Give it a title, an optional note
and the scope: the project, or only you. The selected passages become its sources.

Keeping a memory is a small Thread of its own, of the Workflow **Keep a memory** that ships
with DMW. It is linked both ways with the Thread it came from.

The agent can keep memories too, when a step or the memories skill asks it to. The Thread
then shows "The agent kept a memory" or "The agent proposed a memory".

## Review memories {#review}

The project decides what happens to a memory an agent keeps:

| Policy | The agent's memory |
|---|---|
| keep | counts at once (the default for personal memories) |
| confirm | waits for a person (the default for project memories) |
| off | is refused |

A memory that waits is a review step in its small Thread, listed under **Waiting for you**
for those who may confirm it. A project memory can be confirmed by any member who may change
the project, because it steers everyone's agents. You confirm your own personal memories.

## Find and remove memories {#manage}

Your personal memories are under your profile, **My memories**. To tidy up the project's
memories, run the Workflow **Review memories** from Workflows: it runs in a Thread like any
other.

Removing a memory deletes it for good.

## How agents use memories {#agents}

At the start of a turn the agent gets a short index of the memories that apply, within a
budget, and reads the ones it needs in full. It never copies DMW's memories into its own
memory store.
