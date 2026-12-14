<!-- dmw-skill/1 -->
<!-- item_id: 01a15806-d722-75c5-a78e-28c3d76da4f4 -->
<!-- name: dmw-authoring -->
<!-- description: Search and reuse process items first, then validate and propose changes as one change set to merge. -->
<!-- file: references/process-formats.md = artifact 01a15806-d722-75c5-a78e-28c59ae9f530@a694045a7eb28b22280efad2b80ffa8b2b6342ad -->
<!-- file: references/process-modelling-conventions.md = artifact 01a158a5-a008-7435-93ec-bfd724a218dd@8c414c8ba4d27e66b930e47d6a13515bd6c6c67e -->

# DMW authoring

Use this skill to change process items through one reviewed change set. Only a merged version runs.

Read `references/process-formats.md` for formats and `references/process-modelling-conventions.md` for modelling, reuse, naming and lifecycle rules before writing.

## Tools

| Tool | Use it to |
|---|---|
| `find_process_items` | search steps, sub-Workflows, tools, skills and artifacts by purpose and interface before creating anything |
| `list_process_items` | list process items and their current versions |
| `read_process_item` | read promising matches and affected definitions exactly as stored |
| `item_usages` | identify consumers, bound or pinned versions and fields before changing an item |
| `validate_definition` | check each candidate and fix reported problems |
| `propose_change_set` | propose all changes together as one change set |

## Steps

1. Understand the requested result. If ambiguous, ask one question and stop.
2. Search before creating anything. Read promising matches. Prefer unchanged reuse, then a different data binding, then a parameter or new version, and only then a new item. Never copy one of this project's items to change it slightly. Tools reuse pinned HisQu packages, including Embedding and the others, rather than reimplementing them.
3. Before changing an item, call `item_usages` on its bare ID; read affected consumers and their pinned versions. Read the running Workflow and affected dependencies. Preserve the item's purpose and change only what is needed.
4. Follow pins up through consuming steps, Workflows and parent Workflows in the same change set. Floating artifact references remain bound per Thread.
5. An item of a library this project pins, such as the DMW basis, is changed in this project only by deriving it (`item_usages` names a library consumer's library). Propose one `derive` edit: `source` is the exact version you read, `content` the item with your change, and `within` the Workflow version the request is about: the one the person names or works in, never the Workflow of this Thread when this Thread is the one changing the process. A save target the request gives is decided, as the person's form showed it: "a copy in this project" is this `derive` with `within` the Workflow version the request names, or `null` when it names none, which makes only the copy; "the next version of this project's item" is a `replace`. Ask only when no target is given: if the item then sits in several Workflows and the request doesn't say which, ask which one and stop. DMW makes this project's copy, which records `source` in `derived_from`, copies each library Workflow on the way to `within`, moves this project's own Workflows there to the copy, and runs the new Workflow where the project ran the library's; it refuses a `within` that doesn't run `source`. Never assemble the copies, their IDs or their pins yourself. Everything else keeps its exact pins, all in the one change set. A change every project needs belongs in the library itself, through its own review.
6. Validate every changed item; fix problems and validate again. Stop after 15 item reads if the change or its consumers remain unclear, report what is known and ask.
7. Propose one change set, with what it replaces retired in it ("Versions and lifecycle" in the conventions). Its description names what was reused and why anything new was needed. Address a review's **possible duplicate** finding by comparing the suggested match and reusing or extending it, or explaining the distinct need before merge.
8. Answer in plain words: list changed, reused and retired items, what to check before merging and any tool limitations. Say that the person who asked can merge it alone, and that it runs only after the merge, in a new Thread or a fork of this one.
