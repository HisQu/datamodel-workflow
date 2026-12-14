# RG library move: a targeted seed

Johannes, 30 Nov 2026, 13:47: "we don'T want slop lying around confusing people". The library
audit of that day found Workflows in DMW's library that carry RG's own choices: its
trigger-matching rule (a trigger without a full stop matches as a word prefix) and its
modelling policy (two entries per new term, register word forms, recurring event and state
classes). This seed gives a server's RG project its own copies of them and of what only they
need, and nothing else. It holds no file of its own: `seed.json` names the copies in
`../items`, each new (`null`), so the load never writes over an item the project already holds.

| RG's copy | Kind |
|---|---|
| Build the annotation guideline | Workflow |
| Check trigger coverage | Workflow, step, tool `check_trigger_coverage` |
| Modelling mode: annotate and model | Workflow; step and prompt "Propose the model change" |
| Data modelling, proposed upstream | Workflow (it nests Modelling mode) |

"Embed the corpus" and "Extraction: extract instance data", whose steps select RG's segment
kinds, stay the library's until it has generic versions (orchestrator, 14 Dec): RG keeps
running the library's, so its lists hold one Workflow of each name.

Each copy has the library item's content under a new item ID; steps and Workflows are
`derived_from` the exact library version they copy, and the copies pin each other where the
originals pinned the originals. Everything else they use stays the DMW library's, pinned at
the versions the library holds now, so the project's library pin must hold those versions.

This is stage 1 of two, decided by the orchestrator on 14 Dec 2026 so RG can start every
Workflow at every moment: this load changes nothing in the library, and RG can start both the
library's Workflows and its own until the library's later version retires those only RG uses.
Runs already running keep their pins.

The tool is an executable item. Where the project's merge rules keep an executable change
from its author (the `executable` row, reviews.md R-2), the load stops with "some items lack
a curator" and leaves its change set open; a second RG curator who curates kind `tool`
approves it in Reviews, and the next run merges it. Where the author's own coverage counts,
the first run merges. Load it into one project by its ID:

```
just deploy-load https://<domain> seed-rg-library-move <email> <RG project ID> --password-stdin
```

Run again after it merged, it finds every item at the seed's version and changes nothing.
After it, `seed-rg-library-move-demos` (`../rg-derived/rg-library-move-demos`) moves the
modelling demo onto RG's copy of the prompt.
