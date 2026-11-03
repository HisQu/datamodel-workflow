# Memories

A **memory** is a short note your agents read in later Runs, so they know what you have
learned: a convention, a pitfall, a decision. Each memory points to the passages it comes
from.

Memories are personal: only you see them, and only your own agents read them. What the whole
project should know belongs in a reviewed item, a skill or an artifact instead.

## Keep a memory {#keep}

Select text in a Run, then choose **Keep as memory**. Give it a title and an optional
note. The selected passages become its sources. It counts at once.

Keeping a memory is a small Run of its own, of the process schema **Keep a memory** that ships
with DMW. It is linked both ways with the Run it came from.

The agent can keep memories for you too, when a step or the memories skill asks it to. The
Run then shows "The agent kept a personal memory" or "The agent proposed a personal
memory".

## Review memories {#review}

Your own setting in your profile decides what happens to a memory an agent keeps for you:

| Setting | The agent's memory |
|---|---|
| Keep at once | counts at once (the default) |
| Ask me first | waits for you |
| May not save | is refused |

A memory that waits is a review step in its small Run, listed under **Waiting for you**.
Only you confirm or discard it.

## Find and remove memories {#manage}

Your memories are under your profile, **My memories**, for the chosen project. Removing a
memory deletes it for good.

## How agents use memories {#agents}

At the start of a turn your agent gets a short index of your memories that apply, within a
budget, and reads the ones it needs in full. It never copies DMW's memories into its own
memory store.
