<!-- dmw-skill/1 -->
<!-- item_id: 01a17d13-e087-7305-8655-07650c57db08 -->
<!-- name: memories -->
<!-- description: When and how to keep a memory of exact Thread passages, and how the Keep a memory Workflow and the memory's own Thread work. -->

# Memories

Use this skill when something in this Thread will be needed again in later Threads, word
for word: a decision, a definition the team agreed, a correction a person made. Thread
history stays the main memory; search it with `search_threads` first. Keep a memory only
for what later turns must read without searching.

## When to keep one

- A person says to remember something, or corrects you in a way that will recur.
- The team settles a question whose exact wording matters later.
- Not for what the process items, the ontology or the guideline already say, and never
  for secrets or personal data.

## How

1. Find the exact passages: messages, an agent's last answer or a person's comment. Tool
   results and step outputs are not passages; they can be read again from their versions.
2. Save with `save_memory`: a short title, a note only when the passages need one, the
   reason, and each passage as its entry and the exact `quote`. At most three per turn.
   A memory is your host's alone: only they and their agents read it. What the whole
   project should know belongs in a reviewed item, a skill or an artifact instead.
3. Say in your answer that you kept it. The memory gets its own small Thread. Under the
   host's own `confirm` setting it waits there for them; it is offered to later turns only
   once confirmed.
4. A person can do the same from a selection in any Thread: the "Keep a memory" Workflow
   takes the passages and where they came from. Suggest it when a person asks to keep
   something you cannot save yourself.

## Reading

The turn note lists the memories you may read. Read the ones whose titles fit with
`read_memories`; use `search_memories` when none fits. A memory that turns out wrong is
replaced: save the correction with `replaces`.
