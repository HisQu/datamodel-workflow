# ADR-0044: A project may declare items a tool step keeps up to date; they record what built them

- Status: accepted 2026-11-03 12:14 by Johannes
  ([verbatim](../sources/johannes-intent-2026-10-27-frontend.md), his acceptance of the
  orchestrator's item 4: "Please take all the recommendations as accepted here")
- Date: 2026-11-03
- Deciders: Johannes
- Requirements: FR-VERSION-4, FR-WF-6, NFR-4. Detail:
  [processes.md P-13](../components/processes.md#p-13--sub-workflows-and-input-processes),
  [reviews.md R-3](../components/reviews.md#r-3--inconsistency-and-new-shapes-violations-block-a-merge-other-open-findings-need-an-acknowledgement-q-40).

## Context

Johannes, 3 Nov 09:42, on whether an outdated annotation guideline should only be flagged:

> No, it should be possible to have that rebuild as the default subworkflow it should ofc run byitself its no agent eunning and just tooling, why was that not done like in v1
> Either the guideline should be updated with the ontology update or it should be updated as dependency. The update all the parts that depend on ontology together would make most sense

v1 rendered the guideline again on every publish
(`legacy/dmw/datamodel-workflow/src/datamodel_workflow/routes/ontology.py:463-485`). v2 made it
a Workflow run by hand, and nothing tied it to the change that moves its sources. For a change
set to rebuild such an item by itself, and for its merge to wait for that, the stored formats
must say which item is kept up to date, by what, and what it was last built from.

## Options

1. **Declare it and record a build digest in the item (taken).** Three optional fields, below.
   Freshness compares inputs, as build systems do; nothing is inferred.
2. **Infer it from provenance.** Treat an artifact as tool-made from the change set that
   last wrote it, and stale from what changed since. Rejected after two doubt reviews: hand
   edits, restored bytes, reverts, new modules and crash windows each break the inference.
3. **No format change; rebuild after merge.** Rejected by his words: the ontology change and
   what depends on it land together.

## Decision

Three optional fields. Files without them keep their bytes.

1. **`maintained` in `dmw-bindings/1`:** `{"<role>": {"step": "<step id>@<version>", "output":
   "<output>", "parameters": {…}}}`. The item bound to the role is kept up to date by that tool
   step, run with those parameters. A maintained role is bound, and no two maintained roles
   name the same item.
2. **`built` on artifacts:** `{"step": "<step version>", "digest": "sha256-jcs:…"}`, in a text
   artifact the header line `<!-- built: <step version> <digest> -->`. The digest covers the
   declaration and every item version the step read. Only DMW's rebuild writes it.
3. **`derived_from` holds up to 1,000 entries** (was 50), so a maintained item can name every
   module of a large ontology it reads. A rebuild that would need more fails with its reason.

## Consequences

- A change set that moves what a maintained item reads rebuilds it in the same change set, and
  its merge waits for that (shape A, accepted with this ADR). Built in
  `content/process/maintained_items.py` and `content/services/process/maintained_items.py`.
- Only the rebuild writes a maintained item; any other edit is refused with
  `maintained_item_edited`. To change it by hand, a project first stops maintaining it.
- Items an agent or person makes stay unmaintained and are flagged where a change reads them.
- Tool steps that read the Run (its subject, an earlier output, a picked value or a person) can't
  be declared: their output isn't a function of project content.
