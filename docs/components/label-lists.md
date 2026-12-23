# C-B6 · Label lists: generated from the ontology, adjusted by people

Status: proposed, 2026-10-20 · Owner: module B (`dmw.content.process.label_lists`,
`dmw.content.label_generation`) · Container: DMW server · Language: Python 3.13 ·
Revises the `label_list` kind of [workflows.md](workflows.md) (W-1, `dmw-label-list/1`)

Johannes, on Q-80 (c)
([verbatim](../sources/johannes-intent-2026-10-20.md#answers-to-q-80-condensing-the-v1-workflow-and-q-81-same-day-verbatim)):
"Label list needs to be adjusted for the new core ontology, we might need some form of
contract where we can generate label lists … We failed so far to do this rule based, we
have had the rules for the current label list for the main ontology still there but the
new label list for core is just exemplary, there needs to be ways to adjust it with the
adjustment of the ontology itself."

This document is that contract. In short: a label list is generated from an exact
ontology version by a versioned rule set, which is data. People adjust the result in a
second, separate layer, with a reason for each adjustment. Regenerating keeps the
adjustments and says which of them no longer fit. Both layers are reviewed like any item.

## Responsibility

Keep every label list in step with the ontology version it was made from, so that the
mechanical part is regenerated and only human judgement is reviewed again.

## Satisfies

FR-MODEL-7 (labels from a versioned label list), FR-VERSION-1, 3, 4 (versioned, reviewed,
merged together with the ontology change), FR-VERSION-5 (the conflict check flags label
lists), NFR-4, NFR-13 (rules are configuration, not code), NFR-16 (exact versions);
Q-43's answer (annotations made from a label list and the ontology are bound to that
ontology version).

## Owns

- The item format `dmw-label-list/2` (and reading `/1` as `/2`, L-9).
- The artifact schema `dmw-label-rules/1` (an `artifact` item, [processes.md P-7](processes.md#p-7--what-a-tool-step-produces-values-proposals-and-derived-data)).
- The built-in tool `builtin:generate_label_list@1` and the pure functions behind it.
- Three check kinds (L-8) and four conflict-rule settings (L-7).

Not owned: how a guideline is rendered from a label list (the seed tool
`render_annotation_guideline`, [v1-workflow-as-processes.md](v1-workflow-as-processes.md) B4),
annotations themselves (W-6, module D, Q-43), who curates label lists (module A).

## What v1 shows

v1 kept the rules for the main ontology as comments on top of a hand-made list, and code
that read the ontology.

| Piece | v1 evidence | Rule-shaped? |
|---|---|---|
| Which classes are labels | a hand list of 179 names, headed by four criteria (`legacy/deps/Ontology-Development-guidelines/files/raw/annotation_label_classes.md`) | no: the criteria were applied by hand |
| Marking them | `rg:AnnotationLabel true` on an ontology copy (`…/src/rg_ontology_processor/mark_annotation_labels.py`) | yes, but a copy of the ontology |
| Name, description, note | `rdfs:label` (German first), `skos:definition`, `skos:editorialNote` (`…/generate_annotation_guidelines.py`, `resolve_label`, `get_definition`) | yes |
| Triggers | `rg:stringInRG`, `rg:stringInRGX` (`get_triggers`) | yes |
| Examples | for each trigger, the first `skos:example` that contains it, cut to three words either side, with the `RG III 00034:` prefix stripped; no trigger, no example ("strict mode") (`build_examples_from_triggers`) | yes |
| Grouping ("Kategorie") | the nearest superclass that is not itself a label, else the root (`get_grouping_superclass`) | yes |

The four criteria of the main list: (1) the class has a direct `stringInRG`/`stringInRGX`
counterpart; (2) no parent and child both in the list; (3) no two labels share a
normalised trigger; (4) fine-grained under *Amt*, *Gnadenerweis* and *Vakanzgrund*, with
their abstract parents left out.

**Measured on v1's main ontology** (`files/processed/rg_ontology.ttl`, commit `442b7e9`,
2026-07-20; script run read-only with pyoxigraph):

| | Count |
|---|---|
| Classes | 649 |
| Classes with a trigger (criterion 1) | 541 |
| Names in the hand list | 179 |
| … of which are classes in this ontology version | 166 |
| … no longer classes (stale, silently skipped by v1) | 13 (for example *Akolyth*, *Diakon*, *Subdiakon*, *mit_Praebende*) |
| Criteria 1 and 4 as rules, plus "leave out the archival series under *Kuriale_Ueberlieferungseinheit*" | 451 selected: 151 of the hand list's 166, plus 300 more |
| Trigger groups shared by two or more selected classes (criterion 3) | 25 groups, 48 classes (for example `resign.`: *Pfruendenresignation*, *Resignation*, *Resignationes_I*) |

So the written criteria find almost every label the team chose (151 of 166), but they
cannot say which of the other 300 to leave out. That choice was judgement, and it is why
"we failed so far to do this rule based". The 13 stale names show the second failure: when
the ontology changed, nothing told anyone that the list no longer fit.

**The `core` list.** On branch `core` (`d9cb1be`, 2026-06-12) the list has 9 labels:
*Person, Group, Institution, ActorRole, Place, Diocesis, Event, State,
CurialUnitOfTransmission*, with four criteria of its own (the class exists; it can be
grounded in text spans; structural classes are left out; parents are left out where
children cover the spans, except *Place*/*Diocesis*). The core ontology has no trigger
property: it uses `obo:IAO_0000115` for definitions and `obo:IAO_0000112` for examples of
usage, where the main ontology used `skos:definition` and `skos:example`. Since then
(`coreApplied`, `0147610`, 2026-09-24) core gained *ProvisionEvent*, *IndulgenceEvent*,
*AnnatePaymentEvent*, *EcclesiasticalInstitution*, *Benefice* and *Marriage*. The
exemplary list knows none of them.

**Conclusion for the design.** Rules do the mechanical work well: fields, groups,
triggers, examples, and a first selection. The selection itself needs recorded human
decisions. And both must be re-checked whenever the ontology changes. The contract below
keeps these three apart.

## Concepts

| Term | Meaning |
|---|---|
| **Rule set** | A versioned artifact (`dmw-label-rules/1`) saying which terms are candidates and where each label field comes from. Data, reviewed by an ontology engineer. |
| **Candidate** | A term the rules select. |
| **Generated layer** | What the rules produce from one exact ontology version: per candidate, its key, name, description, guidelines, group, triggers and examples. Reproducible. |
| **Adjustment** | One reviewed human change on top of the generated layer, with a reason: include or exclude a term, set a field, add or remove values, allow an overlap, or add a hand-made label. |
| **Adjustment layer** | All adjustments of a label list. Survives regeneration. |
| **Effective labels** | The generated layer with the adjustments applied. What steps, annotations and the guideline use. Computed, never stored. |
| **Pending term** | A candidate nobody has decided on yet, when the rule set says new candidates wait for a decision. |
| **In step** | A label list is in step at a data model version when it was generated from exactly that version's ontology modules. |

```mermaid
flowchart LR
  ONT[ontology modules<br/>exact versions] --> GEN
  RULES[rule set<br/>artifact, versioned] --> GEN["generate_label_list@1<br/>built-in, pure"]
  GEN --> GL[generated layer]
  ADJ[adjustment layer<br/>reviewed, with reasons] --> EFF
  GL --> EFF[effective labels<br/>computed]
  EFF --> STEP[annotation step<br/>selector label_list]
  EFF --> GUIDE[guideline artifact<br/>render_annotation_guideline]
  STEP --> ANN[annotations<br/>name the label list version]
```

## Decisions

### L-1 · One label list version holds its source pins and both layers

A label list stays one item, so a step still selects one `label_list` and an annotation
still names one `VersionRef` (W-6). The file (`dmw-label-list/2`, canonical JSON, D-4):

```json
{
  "adjustments": [
    {"id": "0192f1a0-…", "op": "allow", "constraint": "parent_and_child",
     "terms": ["https://hisqu.de/fco#Place", "https://hisqu.de/ontology#Diocesis"],
     "reason": "Diocesan phrases take Diocesis; every other place takes Place."}
  ],
  "description": "Labels for marking what a regest contains, on the core ontology.",
  "format": "dmw-label-list/2",
  "generated": {
    "terms": [
      {"candidate": true, "description": "Die päpstliche Verleihung (Provision) …",
       "examples": ["**de prov.** si neutri de prepos. eccl. …"],
       "group": "Ereignis", "guidelines": "Konkurrierende Provisionen …",
       "key": "provisionevent", "name": "Provision",
       "term": "https://hisqu.de/ontology#ProvisionEvent", "triggers": ["de prov."]}
    ]
  },
  "generation": {
    "generator": "builtin:generate_label_list@1",
    "model": ["0192f0c1-…@9f2c…", "0192f0c2-…@41d0…"],
    "rules": "0192f1b3-…@77aa…"
  },
  "item_id": "0192f1a9-…",
  "name": "RG core labels"
}
```

- `generation` pins what the generated layer was made from: the generator, the rule set
  version, and the `VersionRef` of every ontology module it read. Module refs, not the
  collection commit, because the label list lives in the same repository and a commit
  cannot name itself; blob refs are content hashes and avoid the circle (content D-2).
- `generated.terms` holds every candidate, plus every term an `include` adjustment names
  (`candidate: false`), with its fields as the rules produced them.
- `adjustments` is the human layer (L-4).
- The **effective labels** are `effective_labels(generated, adjustments, rules)`, a pure
  function. The `Label` type of W-1 gains `term` (the IRI it stands for, `null` for a
  hand-made label), `group` and `triggers`; `ontology_terms` stays (the term, plus any
  added by an adjustment).

Storing the generated layer, though rules could recompute it, keeps every version enough
on its own (NFR-4): reading a label list never needs the generator, and a later generator
version cannot change an old list.

### L-2 · The rule set is an artifact with schema `dmw-label-rules/1`

An `artifact` item (ADR-0018, `.json`), so no new item kind. Rules can be shared by
several label lists and are reviewed on their own. Validated on commit by a Pydantic
model; unknown keys are rejected.

| Section | Field | Meaning |
|---|---|---|
| `prefixes` | map | prefixes used in this file only |
| `candidates` | `term_kinds` | `class`, `object_property`, `datatype_property`, `individual` |
| | `under` | roots whose subclasses (and themselves) are candidates; empty = the whole ontology |
| | `exclude_under`, `exclude_terms` | subtrees and terms that are never candidates |
| | `require_any_property` | a candidate must have a value for one of these (v1 criterion 1) |
| | `modules` | module `ItemSelector`s to read; empty = all |
| `hierarchy` | `prefer_children_under` | below these roots, a parent with a candidate child is not a candidate (v1 criterion 4) |
| | `other_parent_and_child` | `decide` (both stay; a finding asks, L-8) or `prefer_children` |
| `new_candidates` | | `decide` (a candidate without an include or exclude is pending) or `include` (pure rules) |
| `fields` | `key` | `{"from": "local_name"}` or `{"from": "label"}`, made a valid key: ASCII (ä → ae, ß → ss), lowercase, `_` for anything else; a clash gets `_2` and a finding |
| | `name` | `{"properties": [...], "languages": ["de", "", "*"]}`; fallback: local name |
| | `description`, `guidelines` | `{"properties": [...], "languages": [...]}`: first property with a value |
| | `triggers` | `{"properties": [...], "maximum_words": n or null}` |
| | `examples` | `{"properties": [...], "strip_pattern": RE2, "context_words": 3, "only_with_triggers": true}` |
| | `group` | the display name of `{"from": "nearest_unselected_superclass"}` (v1's "Kategorie"), `{"from": "root"}`, or `{"from": "property", "property": …}` |
| `constraints` | `unique_triggers`, `parent_and_child`, `description_required`, `term_exists` | `check` (a finding) or `off` |

Patterns are RE2, as in segmentation (content D-6), so a rule set cannot hang the server.

**v1's main rules, as data** (the seed `rg-main-v1-criteria`):

```json
{
  "candidates": {
    "exclude_terms": [], "exclude_under": ["rg:Kuriale_Ueberlieferungseinheit"],
    "modules": [], "require_any_property": ["rg:stringInRG", "rg:stringInRGX"],
    "term_kinds": ["class"], "under": []
  },
  "constraints": {"description_required": "off", "parent_and_child": "check",
                  "term_exists": "check", "unique_triggers": "check"},
  "fields": {
    "description": {"languages": ["de", "", "*"], "properties": ["skos:definition"]},
    "examples": {"context_words": 3, "only_with_triggers": true, "properties": ["skos:example"],
                 "strip_pattern": "^\\s*RG\\s+[IVX0-9]+\\s+[0-9][0-9/.\\-]*\\s*:?\\s*"},
    "group": {"from": "nearest_unselected_superclass"},
    "guidelines": {"languages": ["de", "", "*"], "properties": ["skos:editorialNote"]},
    "key": {"from": "local_name"},
    "name": {"languages": ["de", "", "*"], "properties": ["rdfs:label"]},
    "triggers": {"maximum_words": null, "properties": ["rg:stringInRG", "rg:stringInRGX"]}
  },
  "hierarchy": {"other_parent_and_child": "decide",
                "prefer_children_under": ["rg:Amt", "rg:Gnadenerweis", "rg:Vakanzgrund"]},
  "new_candidates": "decide",
  "prefixes": {"rg": "http://hisqu.de/rg_ontology/ontology/",
               "skos": "http://www.w3.org/2004/02/skos/core#",
               "rdfs": "http://www.w3.org/2000/01/rdf-schema#"}
}
```

(The artifact wraps this in `content`, with `format`, `item_id`, `name`, `media_type`
`application/json`, `schema` `dmw-label-rules/1` and an empty `derived_from`.)
Criteria 1 and 4 are selection rules; 2 and 3 are constraints that report, because the
measurement shows they were decided case by case. The hand list becomes adjustments
(L-9): 166 `include`s and, once, a bulk `exclude` of the other candidates with one
reason. The 13 stale names become `orphaned` at the first generation, so the team sees
them for the first time.

**The core rules, as data** (the seed `rg-core`), from core's own four criteria:

```json
{
  "candidates": {
    "exclude_terms": [], "modules": [], "require_any_property": [], "term_kinds": ["class"],
    "exclude_under": ["fco:ExtractedContent", "fco:Assertion", "fco:Participation",
                      "fco:CoherenceContext", "ont:RGStructuralElement"],
    "under": ["fco:Actor", "fco:ActorRole", "fco:Place", "fco:Event", "fco:State",
              "ont:CurialUnitOfTransmission"]
  },
  "constraints": {"description_required": "check", "parent_and_child": "check",
                  "term_exists": "check", "unique_triggers": "check"},
  "fields": {
    "description": {"languages": ["de", "", "*"], "properties": ["obo:IAO_0000115"]},
    "examples": {"context_words": 3, "only_with_triggers": false, "properties": ["obo:IAO_0000112"],
                 "strip_pattern": ""},
    "group": {"from": "root"},
    "guidelines": {"languages": ["de", "", "*"], "properties": ["skos:scopeNote"]},
    "key": {"from": "local_name"},
    "name": {"languages": ["de", "", "*"], "properties": ["rdfs:label"]},
    "triggers": {"maximum_words": 4, "properties": ["obo:IAO_0000118", "skos:altLabel"]}
  },
  "hierarchy": {"other_parent_and_child": "decide", "prefer_children_under": []},
  "new_candidates": "decide",
  "prefixes": {"fco": "https://hisqu.de/fco#", "ont": "https://hisqu.de/ontology#",
               "obo": "http://purl.obolibrary.org/obo/", "skos": "http://www.w3.org/2004/02/skos/core#",
               "rdfs": "http://www.w3.org/2000/01/rdf-schema#"}
}
```

Core has almost no trigger values yet, so `only_with_triggers` is off and examples come
from the usage examples as written. A team that adds a trigger property to core changes
one line of this file, in a reviewed change set, and the next generation picks it up.

### L-3 · Generation is a built-in tool: pure, deterministic, on the server

`builtin:generate_label_list@1` reads the data model version's parsed graph (the reads of
content D-15 already keep it in memory), the rule set and, if given, the previous label
list version. It returns a new `dmw-label-list/2` content: new `generation` pins, a new
generated layer, the previous adjustments unchanged, and a report (L-5).

Built-in rather than an item tool (processes.md P-3): the in-step check (L-8) must
regenerate on the server to compare, and its result must not depend on whose PC ran it.
It calls no LLM and reads only the server's repositories. Rules change behaviour;
the generator only interprets them. A generator that interprets rules differently is
`@2`; lists pinned to `@1` regenerate the same as before.

It runs in three places, all the same function:

| Where | How | Result |
|---|---|---|
| The input process `build_label_list` | a tool step with `propose: {output: label_list, as: {kind: label_list, item: …}}` | a change set with the new label list version |
| A review of an ontology change | "Regenerate here" (L-7) | a commit with the new version, in the same change set |
| The conflict check | a dry run, nothing written | the preview in the finding (L-7) |

### L-4 · Adjustments: what people change, anchored to what they saw

| `op` | Fields | Effect |
|---|---|---|
| `include` | `term` | the term becomes a label, with its generated fields (also if no rule selects it) |
| `exclude` | `term` | the term is not a label |
| `set` | `term`, `field` (`key`, `name`, `description`, `guidelines`, `group`), `value`, `was` | replaces the generated value |
| `add`, `remove` | `term`, `field` (`triggers`, `examples`, `ontology_terms`), `values`, `was` for `remove` | adds or removes list values |
| `allow` | `constraint` (`parent_and_child` or `unique_triggers`), `terms`, `trigger` for triggers | accepts a reported overlap on purpose |
| `add_label` | a whole `Label` with `term: null` | a hand-made label no term stands for |

Every adjustment has an `id` (UUIDv7, stable across versions) and a `reason` (1 to 1000
characters, required). Who made it and when is in Git and in the review record; the file
does not repeat it (D-4).

`was` anchors an override to what its author saw: the generated value (`set`), or the
generated values (`remove`). That is how DMW tells, after the ontology changes, whether
an adjustment still means what it meant.

**Adjustment status** (pure, `adjustment_status(adjustment, generated)`):

| Status | When | Level (L-7) |
|---|---|---|
| `applies` | the term exists and the generated value still equals `was` | none |
| `drifted` | the term exists, but the generated value it overrode has changed since | `check` |
| `redundant` | the generated layer now gives what the adjustment wanted (the fix landed in the ontology), or an `exclude` names a term that is no longer a candidate | `info`: propose dropping it |
| `orphaned` | the term no longer exists in the read modules; if the conflict check found it `renamed_to` another term, that term is offered as the new target | `conflict` |

### L-5 · New candidates wait for a decision

With `new_candidates: "decide"`, a candidate that no `include` or `exclude` names is
**pending**: it is not a label yet, and it is listed in the report and in review for a
decision. Deciding writes an `include` or `exclude` adjustment. With `include`, the rules
alone decide, and only `exclude` removes.

`decide` is the default of the seed rule sets (Q-88), because the measurement shows the
selection is judgement: pure rules would have added 300 classes to the main list. The
cost is one decision per new term, which is exactly the review the team wants when the
ontology grows.

The generation **report** (a value, also stored in the change set's origin entry) lists:
pending terms; adjustments by status; constraint findings; labels added, removed and
changed against the previous version.

### L-6 · Binding annotations to the ontology version (Q-43)

- An annotation set names its label list `VersionRef` (W-6). That version names its
  `generation.model` (module blobs) and `rules`. So every annotation reaches the exact
  ontology version its labels came from, by reference, with nothing copied. This is
  Johannes's "the version here should be bound to the ontology if they are created from
  labellist and ontology".
- **In step:** `in_step(label_list, modules at commit)` is true when `generation.model`
  equals the set of read modules' `VersionRef`s at that commit. It compares references
  only, so it is free to compute anywhere.
- When a step's label list is not in step at the Thread's bound content version, the turn
  still runs, and preparation records `label_list_in_step: false` in `turn_requested`, so
  provenance says so. Normally `main` is in step, because L-7 makes regeneration part of
  the ontology change.
- Q-43 expects two kinds of annotation: what a document contains, and thorough provenance
  annotations that map completely to the data model. These are two label lists with two
  rule sets; nothing in this contract differs between them.

### L-7 · When the ontology changes

```mermaid
sequenceDiagram
  actor P as Proposer
  participant CS as Change set
  participant CC as Conflict check
  actor OC as Ontology curator
  actor LC as Label list curator
  P->>CS: change ontology modules
  CS->>CC: run on the new head
  CC-->>CS: label list out of step (check)<br/>preview: 3 pending, 1 orphaned
  P->>CS: Regenerate here (one click)
  CS->>CC: run on the new head
  CC-->>CS: in step, 3 pending terms, 1 orphaned adjustment (conflict)
  LC->>CS: decide pending terms, re-target or drop the orphan
  OC->>CS: approve the ontology part
  LC->>CS: approve the label list part
  OC->>CS: merge: ontology and label list as one (FR-VERSION-4)
```

1. **Flag.** The conflict check (reviews.md R-5) already connects a label list to its
   `ontology_terms`. It adds a finding `label_list_out_of_step` for every label list that
   is in step at the base and not at the head, with a dry-run regeneration as its preview:
   labels that would appear, disappear or change, pending terms, and adjustments by status.
2. **Regenerate here.** The review page and the MCP tool `regenerate_label_list
   {change_set, expected_head, label_list}` run the generator on the change-set head and
   commit the new label list version into the same change set (needs `propose_change`;
   author: the caller; the report goes into the commit's change-set history entry). So
   the ontology change and its label list merge as one, all or nothing, and the label
   list's curator must approve too (R-2), as FR-VERSION-4's criterion asks.
3. **Decide.** Pending terms, `orphaned` and `drifted` adjustments, and new constraint
   findings appear as findings at their levels. Deciding is an edit to the adjustment layer
   in the same change set (curation-ui.md shows how, with bulk decisions for pending
   terms).
4. **Merge.** Open `conflict` findings need the acknowledgement of R-3, as every conflict
   does (Q-40). An out-of-step label list at merge is a `check` finding: merging it is
   allowed, and the list stays bound to its old modules until someone regenerates.

New `[content.conflict_rules]` settings (installation-wide, Q-68):

| Setting | Default |
|---|---|
| `label_list_out_of_step` | `check` |
| `label_adjustment_orphaned` | `conflict` |
| `label_adjustment_drifted` | `check` |
| `label_adjustment_redundant`, `label_term_pending` | `info` and `check` |

Regeneration is on request, not automatic: a commit the proposer did not make would move
the head under their feet. One click in review, and the agent's `propose_change_set` can
include it in the same turn.

### L-8 · Checks

Three check kinds join every check run whose head touches a label list, a rule set or an
ontology module (content D-13), with the label list's `VersionRef` as check ID:

| Check | Fails when |
|---|---|
| `label_list.in_step` | `generation.model` differs from the read modules at the head (`fail` only if the head changed those modules; otherwise `pass` with a note) |
| `label_list.generated_layer` | regenerating with the pinned generator, rules and modules does not give the stored generated layer (someone edited it by hand) |
| `label_list.constraints` | a constraint set to `check` is violated and not `allow`ed: a parent and child both labels, a trigger shared by two labels, a label without description, a key clash, a term that does not exist |

`label_list.generated_layer` is what makes the generated layer trustworthy: by hand, only
adjustments change a label list.

### L-9 · Lists that exist today

- A `dmw-label-list/1` item reads as `/2` with `generation: null`, an empty generated
  layer, and each label as an `add_label` adjustment. It works as before; checks skip
  `in_step` and `generated_layer`.
- **Adopting rules:** the generator, given a hand-made list, matches its labels to terms
  (by `ontology_terms`, then by local name) and turns each into an `include` plus `set`
  adjustments where the hand-made fields differ from the generated ones. What it cannot
  match stays an `add_label` and is reported. This is how v1's main list (Q-80 (c)) and
  core's exemplary list enter: as reviewed adjustments over generated layers.

### L-10 · The guideline follows the label list

`render_annotation_guideline` (v1 B4) reads the effective labels: groups, names,
descriptions, guidelines, triggers and examples, as v1's `generate_markdown` did, with
the intro and outro from a template artifact instead of constants in code. The guideline
artifact's `derived_from` names the label list version. The chain ontology → label list
→ guideline is then bound version by version, and the conflict check reaches the
guideline through the label list.

## Example: core, from the exemplary list to `coreApplied`

The seed label list "RG core labels" starts from core's 9 labels (L-9: 9 `include`s and
one `allow` for *Place*/*Diocesis*), generated at `core` (`d9cb1be`). A change set brings
the modules to `coreApplied` (`0147610`). The conflict check flags the list; "Regenerate
here" gives:

| Result | Terms | What the curator does |
|---|---|---|
| Pending, new candidates | *ProvisionEvent*, *IndulgenceEvent*, *AnnatePaymentEvent*, *EcclesiasticalInstitution*, *Benefice*, *MaritalStatusState*, *Marriage* | include or exclude each; bulk include the three events with one reason |
| Parent and child both labels | *Event* over the three events; *Institution* over *EcclesiasticalInstitution*; *ActorRole* over *Benefice*; *State* over *MaritalStatusState* | `allow` where the parent stays a catch-all ("other events have no subclass yet"), or `exclude` the parent |
| Adjustments | the 9 `include`s and the `allow` for *Place*/*Diocesis* still `apply` | nothing |
| Generated fields | descriptions and usage examples now come from `obo:IAO_0000115` and `obo:IAO_0000112` of the new classes | read, approve |

The decisions are recorded once. The next core change shows only its own delta.

## Provided interface

| Service · operation | Input | Output | Errors | Idempotent |
|---|---|---|---|---|
| `label_generation.generate` (pure) | rules, data model graph and module refs, previous label list or none | label list content, report | `label_rules_invalid` | yes |
| `label_lists.effective_labels` (pure) | label list content | labels, pending terms, adjustment statuses | — | yes |
| `label_lists.regenerate_in_change_set` | change set, expected head, label list item, actor | `ChangeSetView` | `content_version_conflict`, `label_rules_invalid`, not found | yes for an equal result (no commit) |
| `label_lists.decide_terms` | change set, expected head, label list, `[{term, include or exclude}]`, reason, actor | `ChangeSetView` | as above, `invalid_value` | yes |
| built-in tool `builtin:generate_label_list@1` | inputs `rules` (`item`), `previous` (`item`, optional), data model version | output `label_list` (`item`), `report` | as `generate` | memoised by run digest (P-6) |

HTTP: `POST /content/change-sets/{id}/label-lists/{item}/regenerate` `{expected_head}` and
`…/decisions` `{expected_head, decisions, reason}`, both needing `propose_change`; the
label list item route shows effective labels and statuses. MCP: `regenerate_label_list`
and `decide_label_terms` with the same inputs, within the step's allowed item kinds.

## Required interfaces (ports)

| Port | Provider | Smallest interface |
|---|---|---|
| Data model graph at a version | module B's ontology reads (D-15) | parsed graph of the read modules, with their `VersionRef`s |
| Rename hints | module B's conflict check (R-5) | `renamed_to` for removed terms |
| Change-set commits | module B (D-5, D-17) | commit edits on an expected head |

## Invariants

1. Effective labels are a pure function of a label list version; nothing else changes them.
2. A label list with `generation` names the exact rule set and module versions of its
   generated layer, and its generated layer equals regenerating from them
   (`label_list.generated_layer`).
3. Regeneration never drops an adjustment; it only changes its status.
4. Every adjustment has a reason; every `set` and `remove` names what it replaced.
5. An annotation reaches the ontology module versions of its labels through references alone.

## States and lifecycle

Adjustment status is computed per label list version (L-4), never stored:

```mermaid
stateDiagram-v2
  [*] --> applies: written
  applies --> drifted: overridden value changed in the ontology
  applies --> redundant: ontology now gives the same
  applies --> orphaned: term removed
  drifted --> applies: author updates value and was
  orphaned --> applies: re-targeted to the renamed term
  redundant --> [*]: dropped
  orphaned --> [*]: dropped
```

A term's place in a label list: `candidate → pending → label | excluded`, or
`candidate → label` with `new_candidates: include`; any label can be excluded later.

## Configuration

`[content]`: `maximum_labels_per_list` (2000, exists), `maximum_adjustments_per_list`
(5000), `maximum_label_rule_roots` (200). `[content.conflict_rules]`: the settings in L-7.
The rule sets themselves are project content, not configuration.

## Quality

- **NFR-10:** generation walks the data model graph once per root; the main ontology (649
  classes, 7945 lines) is milliseconds. Results are memoised by run digest.
- **NFR-4:** the generated layer is stored; old versions never depend on the generator.
- **NFR-5:** a rule set that names a missing property or root is valid (ontologies change),
  but the report lists the names that matched nothing.

## Testing

Offline, on a fictional mini ontology: each `dmw-label-rules/1` field; v1's four criteria
(the measurement's cases in miniature: trigger selection, leaves under a root, a shared
trigger, a parent and child); key normalisation and clashes; each adjustment status,
including a rename re-target; reading `/1` as `/2`; adopting a hand-made list;
`generated_layer` failing after a hand edit. With MongoDB: "regenerate here" commits into
the change set, the label list curator's approval is required, and the merge takes both.

## Build in one day

| # | Work | Hours |
|---|---|---|
| 1 | `dmw-label-rules/1` and `dmw-label-list/2` Pydantic models, validation, `/1` read as `/2` | 2 |
| 2 | Pure `generate` over the parsed data model graph (selection, hierarchy, fields, examples) | 2.5 |
| 3 | Pure `effective_labels` and `adjustment_status` | 1 |
| 4 | Built-in tool, regenerate and decide routes, three checks, conflict findings | 1.5 |
| 5 | Seeds: `rg-main-v1-criteria` and `rg-core` rule sets, the core label list (fictional demo variant for the MVP project) | 1 |

The review page's label list view is part of [curation-ui.md](curation-ui.md).

## Open points

New: Q-88 (do new ontology terms wait for a decision before they become labels? L-5).
Q-80 (c) (seeding from v1) stays as asked. Regenerating inside the ontology's change set
follows FR-VERSION-4's criterion and needs no question.

## Carry-over

When Q-80 (c) is answered yes: v1's four main criteria and field sources become the seed
rule set `rg-main-v1-criteria`; the hand list becomes adjustments (L-9); core's exemplary
list becomes the seed core label list. Matrix rows to add then. No v1 code is carried;
`generate_annotation_guidelines.py` is evidence for L-2 and L-10.

## As built

The Library's Label lists tab offers New label list and Edit forms for the current
`dmw-label-list/1` format: name, description and ordered labels with keys, display names,
descriptions, guidelines, examples and ontology-term IRIs. Names, descriptions and guidelines
stand in English and German side by side; a label's texts stay with it when its key changes
and go with it when it is removed. A review shows every changed text in any language and a
changed order of the labels, and a list's page shows its labels in the reader's language.
Drafts pass the server's definition check and save into change sets for review. All current
content fields are editable; file format and item identity are server-managed. Groups, generation rules
and adjustment layers described above remain later work.
