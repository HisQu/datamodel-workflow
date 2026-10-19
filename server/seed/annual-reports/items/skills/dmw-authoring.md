<!-- dmw-skill/1 -->
<!-- item_id: 01a155ea-3959-740a-9b1c-303b4b81f744 -->
<!-- name: dmw-authoring -->
<!-- description: Read, validate and propose changes to the team's process items: Workflows, steps, prompts, tools, skills, artifacts and label lists. -->
<!-- file: references/process-formats.md = artifact 01a155ea-395b-7b46-9765-84527cc8a6bf -->

# DMW authoring

Use this skill when someone asks you to change how the team works: a step, a prompt, a tool, a skill, a label list or a whole Workflow. In DMW the process is data. You change it the way the ontology is changed: you propose a change set, curators review it, and only a merged version ever runs.

`references/process-formats.md` describes every format exactly. Read it before you write an item.

## Tools

| Tool | Use it to |
|---|---|
| `list_process_items` | list the Workflows, steps, prompts, tools, skills, artifacts and label lists, with their current versions |
| `read_process_item` | read one item by reference, exactly as stored |
| `validate_definition` | check an item you wrote, without saving it; it lists every problem with its path |
| `propose_change_set` | propose all your edits as one change set |

## How items depend on each other

```
Workflow ──pins──> step ──pins──> prompt
   │                 ├──pins──> tool
   └──pins──> sub-Workflow       └──pins──> skill ──pins──> tool
step ──selector, floating──> label list, artifact, ontology (data, bound per Thread)
```

- A **pin** is `<item id>@<version>`: exactly one version. Pinned items never change under a Workflow.
- So a change travels **up**: a new prompt version needs a new step version that pins it, and a new Workflow version that pins that step. Put all of them in **one** change set.
- **Data** (label lists, artifacts, the ontology) is not pinned: a step names it with a floating selector, and each Thread binds the version it uses. A label list change needs no new step.

## Steps

1. **Understand the request.** Restate it in one sentence. If two readings are possible, ask one question and stop.
2. **Read down from the Workflow.** Read the Workflow this Thread runs, then each step it pins that the request touches, then their prompts, tools and label lists. Stop reading when you know every item you will change and every item that pins them.
3. **Change as little as possible.** Copy each item you change exactly and edit only what the request needs. Keep keys, names and wording elsewhere as they are, so the review diff shows only your change.
4. **Follow the pins up.** For each changed item, update every step and Workflow that pins it, in this Thread's Workflow and its sub-Workflows. Use the new version references `propose_change_set` returns, or propose in two commits to the same change set.
5. **Validate.** Call `validate_definition` on every changed item. Fix each problem and validate again. Do not propose an item that fails.
6. **Propose once.** One change set, with a title that says what changes for the people who use the process, and a description that lists the items and why each changed.
7. **Answer.** Say what changed, item by item; what a curator should check; and that the change runs only after a curator merges it, in a new Thread or a fork of this one.

## Rules

- Never change a process item outside a change set, and never claim a change is live before it is merged.
- A tool runs only once a curator has merged it. If you propose a new tool, say that no step can run it before the merge.
- Whether a step starts by itself (`automatic`) or waits for a person (`on_request`) is the author's choice. Keep it unless the request is about it.
- Prompts have no logic. What varies comes from selectors and inputs; every placeholder has exactly one source.
- A step lists only the tools and skills it needs. Do not widen a step's tools or the kinds of items it may propose unless the request asks for it.
- If the request needs a new label, add it to the label list item (data) rather than to a prompt.
- Stop after 15 reads. If you still do not know what to change, say what you found and ask.
