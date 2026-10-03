# Workflow system design: versions, store, review and the work UI (2026-10-03)

This is about how people design workflows, run them, review them, and keep the results manageable. It is grounded in what DMW already has: `Contracts.md`, the step registry, recipe schema 3, `AutomationPolicy`, the labellist versioning contract and the example ranker.

## 1. The picture

There are three layers. Each layer only points down.

| Layer | What it is | Where it lives | Can it change? |
|---|---|---|---|
| **Definitions** | ontology release (modules, shapes, CQ catalogue, labellist, guidelines), workflows, step types | Git | only by a new version |
| **Work** | threads, runs, and each step's output with its checks | Mongo | append-only; a run is frozen when it starts |
| **Knowledge** | accepted results, and released data in the triple store | Mongo (accepted pointer per document) and the store (named graphs + provenance) | only by accepting or releasing something new |

Every result points to the exact definitions it was made with. Every thread points to the exact workflow version it ran. Nothing else links across the layers. That's what keeps it from turning into a mess.

## 2. What is versioned, and how

| Thing | Identity (exact, for machines) | Name people see | Already decided? |
|---|---|---|---|
| Ontology release, including its labellist and guidelines | Git commit + closure hash | **semver tag per branch**, e.g. `core 1.4.0` | yes: the labellist has no version of its own; it shares the release's |
| Workflow | Git commit of the YAML + recipe hash | **semver**, e.g. `NER & OPA 2.3.0`; DMW suggests the bump from the diff (major: ports or output type changed; minor: prompts, examples or checks changed; patch: wording) | yes (2026-10-03) |
| Step type ("My steps") | same as a workflow (it's a saved piece of one) | semver, like workflows | yes |
| Source record | immutable revision, content hash | `regest-1 v3` (linear) | yes. A text correction has no "compatibility", so semver makes no sense here |
| Result (annotation, model, CQ decision, extraction) | content hash + the run and definitions it came from | `revision 2`, "accepted" | yes |
| Run, thread | id + frozen `PreparedRun` hash | thread title | yes |

**Rule (forced):** a run always stores the exact identity of everything it used. Semver is only the human name, and the language for choosing things: "examples made under `core 1.x`".

**Semver meaning for ontology releases:**
- **major:** a term is removed or renamed, or its meaning changes. Old results may no longer fit.
- **minor:** terms, labels or shapes are added. Old results still fit.
- **patch:** wording, documentation, fixes that don't change meaning.

## 3. One kind of node: a function

Every step is a **function node**, whatever it does:
- **inputs:** typed ports
- **config:** a prompt for AI steps, rules for computed steps, a question for human steps
- **output type**
- **checks**
- **gate:** pause for review, or continue

Annotation isn't a special workflow. It's a function whose output type is *spans over the source*. Three generic behaviours follow from the output type, not from the step:
- any output that points into the source **highlights the source**
- any output gets the **viewer for its type** (spans, statements, questions, report)
- any output type can be an **example input** for a later run

Inputs are nodes too: corpus, ontology release, examples, saved results, instruction. Their settings say *which version* and *how many*.

**Forced:** a user-made step type can only configure an existing kind (prompt, ports, examples, tools, extra checks, gate). A new output type still needs a registry entry in code. That's what keeps parsers and checks trustworthy.

## 4. Review is part of the node structure

**Forced (central rule):** review is a **human step node**, never a hidden flag. The automation level decides only:
- whether a human node **pauses** the run, or
- **passes automatically**, which is allowed only when every check passed.

So the same workflow serves design, with review everywhere, and batch extraction, with auto-accept of fully valid results. You only flip gates; the graph stays the same. Today's recipe already has this: `AutomationPolicy{automatic_acceptance, human_steps}`.

Where the gates sit is up to the person who builds the workflow (WP29/WP30). DMW adds no default of its own.

## 5. Runs are frozen; done steps are fixed

**Forced (contracts 6.3 and 7.1):**
- A run freezes all inputs when it starts.
- A completed step is never changed. Its paid AI call is never repeated.
- A change means **continue**: same thread, compacted, or a new thread. That creates a new run that reuses the frozen earlier results, so nothing already done is paid for again.
- **"Rerun from this step"** is the same thing. It reuses the results up to that step (`ArtifactRef` reuse) and runs the rest under the current or a chosen workflow version.

## 6. Examples: chosen by version, checked by eye

- **Forced:** only **accepted** results can be examples, and only when made under a definition version the example node allows. The user sets this per node as a semver range: exact `1.4.2`, `1.4.x`, `1.x` or any.
- **Ranking:** top-n by similarity. The preview runs the **same query the run will run**, so what you see is what the model gets.
- **Missing today:** the ranker exists internally (`knowledge/examples`, `runtime/pipeline_examples`), but **there's no HTTP endpoint** for "top n for this record". That's one small route. The half-second target is plausible but hasn't been measured.
- **Every example can be checked in place:** its source with highlights, its output, who accepted it and when, which version it was made under, and why it was picked (similarity). That way you can judge whether it teaches what you want.

## 7. The store stays clean

**Forced (contracts 4.5, 4.8, 7.4):**
- The triple store holds **only accepted, released results**: one named graph per release, plus a provenance graph.
- Drafts never go into it.
- Draft checks run in an isolated, temporary store (`dmw-store-check/1`).
- Old releases stay readable.
- Results made under an older definition keep their version label. When a new version appears, section 7a decides what gets flagged.

## 8. What this means for the UI

- **Workflows view (design):** a full canvas. The selected node opens one panel: config, input preview, output preview, checks, gate.
- **Thread view (work):**
  - The thread's workflow appears as a **collapsible strip** at the top, showing that exact version's nodes with run status.
  - Done nodes are read-only and offer "rerun from here".
  - **One node panel is open at a time:** the one that needs you, or the one you clicked.
  - The source sits next to it and is highlighted by whatever the open node outputs.
- **Example node panel:** a semver selector, a live top-n list, and each example opens with its source and output.
- **What gets space:** things you read or act on (source, output, the review), not labels.

## 7a. When a definition changes: flag what is actually hit

A new ontology release or workflow version doesn't flag everything. DMW works out what the change actually touches. The ontology store and the class models already hold the facts this needs.

1. **Diff the releases.** Compare the two closures term by term: removed, renamed, meaning changed (domain, range, hierarchy, definition), shapes changed, labellist or guideline text changed, CQ expectations changed. Release notes and the commit message supply the *why*.
2. **Find what's hit.** Each accepted result knows the terms and labels it uses: annotation labels resolve to class IRIs; models and extractions are triples. A result is hit only if it uses a changed term, or sits under a changed class or shape.
3. **Check objectively.** Re-run the new release's checks (SHACL, CQs, consistency) on every hit result in the isolated draft-check store. This is cheap, needs no AI, and gives each hit a severity:

   | Category | Meaning | What happens |
   |---|---|---|
   | **Breaks** | fails the new contract (removed or renamed term, shape violation, failing CQ) | must be fixed before it can be used as an example or released again |
   | **Check** | still passes, but uses a term whose meaning or guideline changed | flagged for review; still usable as an example if the node's range allows |
   | **Unaffected** | doesn't use anything that changed | nothing happens |

4. **Change dialog.** It lists the hit results by category and offers to **create a migration workflow**. The user builds this like any other workflow. It's seeded with exactly what changed since the result's version and why, plus suggestions for porting automatically:
   - deterministic renames as a `map` step
   - meaning changes as an AI step with the change context
   - a review gate wherever the user wants one
   
   Running it over the hit results is an ordinary batch. Each ported result becomes a new revision, made under the new version.

5. **Workflow versions.** The same idea applies: old results stay as they are. A result is only hit if the new version changes the output type or the checks; then the new checks are re-run on it.

## 9. Decisions

| # | Decision | Source |
|---|---|---|
| 1 | Workflows and step types use semver, with the bump suggested from the diff | your answer, 2026-10-03 |
| 2 | Example version range: set per example node by the user | your answer |
| 3 | Review gates: placed by the user in the workflow; automation only turns a human node into "pass when fully valid" | WP29/WP30, WP21-AC3 |
| 4 | Old results: flagged only when a change actually hits them, by severity, with a migration workflow on offer (section 7a) | your answer |
| 5 | Sharing: personal workflows and step types first; the project default is never overwritten; publishing to the project library is a reviewed Git revision, like an ontology release | refactor plan (defaults never overridden) and W8-AC2 |
| 6 | Rerun from a step: allowed. It reuses earlier frozen results and starts a new run in the same thread | contracts 6.3, 6.4 and 7.1 |
| 7 | Auto-accept: the per-batch checkbox. It applies only to human nodes the workflow marks as automatable, and only to fully valid results | D4, WP21-AC3 |

## 10. Backend needs found here

- `POST /api/examples/search`: top-n eligible examples for a record, with similarity, version and acceptance facts. It reuses the existing ranker.
- Input nodes in `GET /api/recipes/{id}/graph`: the release, examples, corpus and saved results as nodes, not just a plain list.
- An ontology release diff plus impact query (section 7a), built on the snapshot closures and the draft-check store.
- Step types: saved, semver-versioned recipe fragments that configure an existing kind.
- The thread's frozen recipe version shown as a graph with run status per node. This is already in the run checkpoints.
