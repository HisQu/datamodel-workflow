# The DMW library: the base rules of the process graph

This seed holds what every project's process items are checked against
([process-governance.md](../../../docs/components/process-governance.md) PG-3, PG-4): one
shapes item and eight competency questions, all with `graph: process`. They run on the
process graph, the description of a project's Workflows, steps, prompts, tools, skills,
artifacts and label lists in the DMW process vocabulary `dmw-process@1`
(`server/src/dmw/content/process/graph/dmw-process.ttl`).

| Item | What it says |
|---|---|
| `shapes/dmw-process-shapes.ttl` | PS-1 to PS-12: names and descriptions, what a Workflow gives, library bindings, naming, orphans, pins and the lifecycle, deprecation reasons, exact copies, dependency direction, curators |
| `competency-questions/pcq-1-…` to `pcq-7-…`, `pcq-9-…` | Impact of a tool change, steps that change the ontology, items without a curator, pins of deprecated items, unbound roles, readers of an artifact, tools that call a model, results of a withdrawn item for re-review (PCQ-8 is reserved for skills per model) |

PS-3 (pins resolve, no cycles) and PS-9 (a tool's runtime, pinned dependencies and limits)
are definition checks in code: the runner needs them, so a commit is refused without them.

## How they run

Any change set that touches a process item, a shapes item or a question gets a second
check request on the process graph of its head, if the project holds process shapes or
questions. Its report is the check run's process section. A violation, or a question whose
expected result does not hold, is an open finding the merging curator acknowledges
(reviews.md R-3, Q-40). Warnings never block.

## Loading

Until library projects exist (lane B, GW-7), load this seed as a project of its own, or
copy its items into a project to try them there:

```sh
uv run --no-sync python -m dmw.seeding.command --project "DMW library" \
    --email <curator> --seed-directory seed/library
```

Teams extend the rules with their own `graph: process` shapes and questions. They change
these base items only through review here.
