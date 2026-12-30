# C-B3 · Reviews, discussion and the conflict check

Status: draft for M5 · Owner: module B (`dmw.content.reviews`, `dmw.content.conflicts`,
`dmw.content.discussions`); "save as Workflow" in module C (`dmw.threads.workflow_saving`)
· Container: DMW server · Language: Python 3.13

The part of project content ([content.md](content.md)) that turns a change set into a
review: curators decide, everyone discusses, and DMW shows which earlier decisions the
change now conflicts with. Johannes calls this the main selling point: no single ontology
designer is the bottleneck; a change is applied at once, DMW shows what it conflicts
with, the team decides or discusses, someone approves, and admins decide who
([how to notice DMW does better](../sources/johannes-intent-2026-10-19.md#how-to-notice-dmw-does-better-than-xd-same-day-verbatim)).

## Responsibility

Record who decided what on which exact change-set head; attach comments and issues to any
item; compute, for every head, which connected items a data model change affects and how much;
and save a Thread's path as a Workflow proposal.

## Satisfies

FR-VERSION-3 (outcomes with reviewer, time and reason), FR-VERSION-4 (each curator approves
their own items of one change set), FR-VERSION-5 and §6.10 (conflict check, default rules
as configuration), FR-VERSION-6 (comments and issues on any item), FR-ACCESS-3 (per-process
curators), FR-WF-3 (save as Workflow); NFR-1 (one review page, UX-7, UX-25), NFR-13 (rules
in configuration), NFR-16 (every decision, finding and comment names exact versions).

## Owns

- Review decisions (`content_review_decisions`), conflict check runs
  (`content_conflict_checks`), comments and issues (`content_comments`,
  `content_issues`), and pictures on issues (`content_discussion_images`), all in MongoDB.
- The item kind `few_shot_example` and its format `dmw-few-shot-example/1` (R-6).
- The configuration section `[content.conflict_rules]` (R-5).

Not owned: who curates what (module A, Q-29), how checks run (module D), the Thread log
(module C).

## Decisions

### R-1 · A review decision is a record per curator and exact head

| Field | Meaning |
|---|---|
| `decision_id` | UUIDv7 |
| `change_set_id`, `reviewed_head` | the change set and the exact head the curator saw |
| `reviewer` | user ID |
| `kind` | `approve`, `request_changes`, `scrap` or `merge` |
| `covered_items` | the touched items (kind, ID) the reviewer curates, fixed when the decision is made |
| `comment` | Markdown, up to 10000 characters; required for `request_changes`, `scrap` and `merge` (its reason) |
| `acknowledgement` | `merge` only: what the merging curator accepted knowingly (R-3) |
| `at` | server time |
| `answer_key` | the key of the Thread answer that carried it, if any; a repeated answer is decided once |

- Decisions are append-only. Each is written first into its change set's record, in the
  same conditional write as its transition, and copied to the decision log after under its
  own ID; a merge decision there is the merge's durable intent, fenced like the merge
  ([ADR-0026, option A](../adr/0026-reviews-and-server-actions-as-process-steps.md#6-option-a-accepted-by-johannes-2026-10-27)). They are the reviewer records FR-VERSION-3 asks for; the
  change-set history (D-5) keeps the state transitions with the same reason.
- `request_changes` is the `send_back` event and `scrap` the `scrap` event of the
  change-set state machine; `merge` is `merge`. `approve` changes no state. So there is one
  way to send back, scrap or merge: through a decision. The old `/send-back` and `/scrap`
  routes are replaced by `POST …/decisions`.
- **Who decides:** a member who curates at least one touched item (FR-ACCESS-3). The API asks
  module A item by item and hands module B the covered items; B never checks permissions
  (architecture §4.3). A change set that touches nothing is still scrapped by any
  contributor (as in M2), recorded as a `scrap` decision with no covered items.
- **Stale decisions are rejected.** `reviewed_head` must be the change set's current head;
  otherwise nothing is written and the caller gets `review_decision_stale` (409) with the
  current head. A later commit makes earlier approvals *outdated*: they stay in the record
  and are shown as "approved an earlier head", but count for nothing.

### R-2 · Merge needs every touched item's curator

A change set merges only if, at `reviewed_head`, every touched item is covered by an
approval of one of its curators. Every touched item needs curator coverage at the current
head. An author's own coverage counts only when the project's
[ADR-0028](../adr/0028-who-may-merge-their-own-change.md) policy permits it for that item's
computed change class. The merger's approval is evaluated by the same rule. Formally: the
union of `covered_items` of `approve` decisions on `reviewed_head`, plus the merger's covered
items where that policy lets them count, contains every touched item. Otherwise
`review_approvals_missing` (409) lists the uncovered items, and nothing is written.

With per-item curators (Q-29), a change set touching two Workflows with different curators
needs both (FR-ACCESS-3's criterion), and a change set with an ontology module and its
label list waits for both curators while staying one all-or-nothing merge (FR-VERSION-4,
Q-22).

Coverage is fixed at decision time. If an assignment is removed later, earlier approvals
still count; the decision names who approved and what they covered then (Q-67).

**Executable items (security review H-1, 2026-10-20; ADR-0028).** A tool runs on the PC
of whoever hosts a Thread, so in a shared project its author must not be its only
reviewer, unless the project's rule allows it for that author's column. Executable changes use the executable row of the same project policy.
Classification uses both sides of the diff (ADR-0028 D2), including deleted skills.
`creator_curates` assigns curators (after the switch to groups as permission sets: puts the
creator in the project's Curators; ADR-0028's 1 Nov amendment); it grants no separate
self-merge exception. Skills
with non-Markdown bundled files (anything but `.md` or `.markdown`, case-insensitive)
remain executable; text-only skills are `process` changes. Bundled tools are also reviewed
as tools themselves. Where the policy refuses an author's own coverage,
`review_approvals_missing` also lists `second_reviewer_items`
([accounts.md ST-2](accounts.md#st-2--what-is-applied-today-and-the-seams)).
Applied: every class's row (since 9 Dec 2026; before, the executable row only), per
item by its class, by the column of the author whose approval or merge is counted (project
administrator or contributor); `only_without_other_curator` asks whether someone else
curates that item. The routine classes (`editorial`, `process`) never keep a curator's own
item. The refusal names each kept item's class (`second_reviewer_kinds`).
Other items of the same change set count by their own class's row. An author who may
propose changes also covers their own work without curating it (ADR-0028 amendments of
25 Nov and 14 Dec; Johannes, 14 Dec 13:18: "the people in the project are trusted"): B classes
every touched item (`own_work`: each with its class, an item with a removed file left out), A
answers each by the row of its class in the author's column, the `process` row for a routine
class (accounts.md ST-2), and the API counts those items for the merge of one of the change
set's authors alone, through the review routes and a Run's merge step alike. The author of a
change an agent proposes in a Run is the Run's host, and the merge step runs as the person who
answered it, so a merge stays a person's act. Approvals, requests and marks record curation
only; the summary names `caller_own_work` apart from `caller_curates`. By default every row a
merge reads is `allowed`: in a default project a member creates, changes and merges a tool,
an ontology change or a retirement alone; a project that wants review sets a row stricter.

### R-3 · Inconsistency and new shapes violations block a merge; other open findings need an acknowledgement (Q-40)

Johannes decided Q-40 on 2026-10-20: logical inconsistency blocks a merge; other failing
checks and conflicts need the explicit acknowledgement. He revised it on 2026-10-29 for
SHACL: "Yes please, it needs to do a SHACL revision, either or a revision on the modelling
itself, so that we can be sure it actually stays consistant"
([his words](../sources/johannes-intent-2026-10-26.md), 29 Oct about 15:05). Built
provisionally, awaiting acceptance: the ratchet below is a design point of the
orchestrator's brief, not his words.

- **Inconsistency blocks:** a failing consistency check of the model (`kind: consistency`,
  `fail`) at `reviewed_head` refuses the merge with `merge_blocked_by_inconsistency` (409)
  and the failing check IDs in `details`. No acknowledgement overrides it; the change set is
  fixed first.
  The review says why before it offers anything (built provisionally 16 Dec, awaiting
  acceptance; Johannes, 16 Dec 19:27 and 19:28: "THen this needs to be guided on the correct
  page after the checker ran i guess?", "We need to inform the user first why it works",
  "Can't let him randomly find IDs"): under the failing check, each item the change set leaves
  as it is whose graph states a node a failing finding is about, by name, with those findings
  (`merge_blocks.contradicting_items`, from `stating_items` in `conflicts/item_usage.py`), and
  then, for each by name, what can be done: one that may be removed as it stands (a kind an
  import may retire, `upstream_changes.RETIRED_KINDS`, that no upstream pin names) is retired
  in this change set through its own commit route, as any edit of it is; its new head is
  checked again. Any other is revised. No item ID is shown or asked for. The change set keeps
  its key and its review: an import's change set is resumed with the retirement, not scrapped.
- **An unchecked head blocks until it is checked:** a head no check run covers cannot
  show it is consistent, so it refuses the merge with `merge_blocked_unchecked` (409), and
  no acknowledgement overrides it. Every write checks its head (D-13); where those checks
  did not run, the review shows the block (`unchecked` in `merge_blocks`) with the next
  step `check`, and "Check this version" beside the block (built provisionally, awaiting acceptance; the conflicts card then shows no second one) runs them on request (`POST
  /content/change-sets/{id}/checks`, the checks with the conflict check). Who may propose
  changes in the project, or curates an item the change set touches, may ask for it, so
  every curator who may merge can. The rules here then judge what they find. A merge or a
  Thread's merge admission asked on such a head starts its checks itself, as a request, and
  waits for none: it refuses with `details.reason` `checks_running`, or `checks_failed` with
  `check_failure`, the code of why the head's last check could not run, which runs again. The
  person merges once the checks have run (rule.dmw-product-defaults: never stuck on a bare
  refusal). The review page never sends that merge: its Merge waits on the block while its own
  start on opening runs the checks. A merge
  decision recorded before Git published it is held to these rules when it is retried
  (an earlier release recorded merges of unchecked heads); one Git already merged
  completes as recorded. This differs from a check that ran and could not decide
  (`cannot_run`), which keeps the acknowledgement (Q-40). Built provisionally, awaiting
  acceptance: the orchestrator's reading of Q-40, not his words.
- **New shapes violations block, as a ratchet:** a `sh:Violation` that a shapes check of
  the model or of the process graph (PG-3) finds at `reviewed_head` and that the change
  set's base did not have refuses the merge with `merge_blocked_by_shape_violations` (409):
  `introduced_count`, `pre_existing_count` and the first violations in `details`. No
  acknowledgement overrides it; the change set is revised, its model or its shapes, and
  checked again. A violation the base already has is listed and never blocks, so a project
  is not stopped by data it already holds; its failing check still needs the
  acknowledgement below.
  - *The base* is the change set's diff base (its merge base with `main`), checked once per
    change set without a change context and stored as a check run of the change set at the
    base commit, with its process graph's checks where the head's process checks found a
    violation (`base_check_run`, shared with R-5's regressions). It is checked only for a
    head with shapes violations, when the review page or a merge asks.
  - *A base this server cannot check:* a base whose DMW process ontology lacks a term this
    server writes (M-4: a project waiting for its DMW library update, or the DMW library's
    own project before its load brings the release's core) has no process graph this server
    can check. The head's process findings are then compared with an empty base, unless a
    run stored for that base earlier holds its process report: every process violation at
    the head counts as the change's and blocks, with no acknowledgement. Strict by choice:
    a basis update whose release's shapes flag data the project already holds is fixed in
    the release (its items or a shape that starts as `sh:Warning`), not waved through
    (`base_check_run`; the orchestrator's decision of 9 Dec, built provisionally, awaiting
    acceptance).
  - *The same violation* is the same shapes item (a new version of it counts as the same
    check), focus, rule and message, with every item version IRI read as its item's: a
    change that writes a new version of an item does not make the violations its older
    version had new. A focus that is a blank node is read without its label, in the message
    too. Each occurrence counts once.
  - *Only `sh:Violation`* counts. Warnings and infos never block; a shapes check that did
    not run (`cannot_run`) or a question that is `not_checked` never blocks: they need the
    acknowledgement as before. A shape that is a warning where an item is untouched and a
    violation where the change touches it (PS-7, PS-13, PS-14) blocks the change that
    touches it.
  - *Test data* ([checks.md X-05](checks.md)) is held to the same ratchet, by check (the
    orchestrator's D-3, 30 Oct, from his 15:05 words above): an example whose expected
    violations held at the base and no longer hold at the head was broken by the change, so
    it blocks with its findings. One that already failed at the base is listed and needs the
    acknowledgement; one the base lacks or did not run is not compared. A failing example
    makes the base be checked, as a shapes violation does.
  - *New shapes find old data:* a shapes item the change adds or changes, or a library
    version a repin brings, may flag items the base held. Those violations are new to the
    check, so they block; the change set fixes the items or the shapes (a new shape can
    start as `sh:Warning`).
  - *Cut lists:* a check lists at most `maximum_findings_per_check` findings, violations
    first, and the engine counts every violation (`violation_count`, stored with the run).
    A listed head violation that a fully listed base lacks is new. Beyond that, two lower
    bounds count new ones (`unlisted_introduced`, blocking too): the listed head violations
    the base lacks, less the base's violations its list does not show; and the head's
    surplus over the base. What neither decides is named as not compared
    (`uncompared_check_ids`) and blocks nothing; its failing check needs the
    acknowledgement. So does a check whose base did not run: the model's report and the
    process graph's are each compared with their own at the base, and a base report that
    stopped as a whole leaves only its own checks uncompared. A base that stopped for a
    passing reason is checked again.
  - *The send-back report* lists as many new violations as the configured comment limit
    holds (at most 20; the review carries `maximum_comment_characters`) and counts the
    rest.
- **Where it shows:** the review page reads the same rule (`merge_blocks` on the review):
  the blocks, each introduced violation and the pre-existing ones, on an open or sent-back
  change set. A reader that never shows them, such as seeding, reads the review with
  `merge_blocks=false` and gets `null`, so no base is checked for it. The agents' change-set digest (`merge_blocks`) lists them for the step a
  send-back reaches. The process item editor asks the same shapes about a draft before it
  is saved (`check_shapes` on the definition check): the process graph a save would give,
  with the draft as its change context, compared with `main`'s checks. Not for a draft of
  the project's bindings: the checks read `main`'s pins, so only the review checks new ones.
- **The way back** is the review's send-back (ADR-0026 Q6, F95's loop): it makes the step
  that produced the change set due again with the curator's comment, which carries the
  violation report. A blocked merge never merges and records nothing.
- **Replays of recorded merges** (a seed's change set history, the DMW library's load at
  every start) check recorded versions on today's process graph (the library's load only the
  last of them: ADR-0037, amendment 4), which is why seeding
  already acknowledges their failing process checks. Their acknowledgement says
  `replays_recorded_history`; then shapes violations don't block, inconsistency still
  does. Only who may restore a seed's recorded reviews (`manage_accounts`, ADR-0027) may
  say it: the installation's account and administrators. Built provisionally, awaiting
  acceptance: it decides who may merge past the block.
- **Open findings at `reviewed_head`** are: no check run (which also blocks, above); a
  check run with any `fail` or
  `cannot_run` result; a model competency question the change set adds or changes that is
  `not_checked` (`unchecked_question_ids`; the orchestrator's D-2, 30 Oct, after Q-40's
  "not-run checks keep the acknowledgement"; one the change leaves alone is not open, and
  neither is a process question, which PG-4 asks on demand by design); no conflict check
  run; any finding at level `conflict`. A seed's load acknowledges the questions the seed
  holds without an expected answer, and nothing else.
- If there are any, the merge body must carry `acknowledgement: {check_run_id,
  conflict_check_id, note}` naming the exact runs the curator saw (`null` where the run is
  missing) and a note of 1 to 2000 characters. Without it: `review_acknowledgement_required`
  (409) with the open findings in `details`. With runs other than the latest at the head:
  `review_decision_stale`.
- The `merge` decision records the acknowledgement with the counts it covered: failing and
  not-runnable check IDs, the unchecked questions, conflict findings, and whether a run was
  missing (no merge since 7 Dec; earlier ones may say so).
- The rules are pure (`open_findings`, `merge_blocks`, `shape_violations`); changing the
  policy changes only them.

### R-4 · Review state is derived, never stored twice

`review_summary(touched items, decisions, head)` is a pure function. It gives, for each
touched item, the reviewers whose current-head approvals (or merge) cover it, the uncovered items,
each reviewer's latest decision and whether it is outdated, and whether the caller could
merge now (their coverage plus approvals covers everything). The review page and the list
show this; nothing stores it.

### R-5 · The conflict check (FR-VERSION-5, requirements §6.10)

Runs on every change-set head right after its check run (same triggers as D-13), and on
request. It is a pure function of five inputs, gathered by the service:

1. **Term changes.** For every term that a triple differing between the data model graphs
   (all ontology modules, so a triple that only moved between modules is no change) at the
   diff base and at the head is *about*, outside the W3C and SKOS vocabularies (data
   model-wide). A triple is about its subject, and about its object too when it is
   symmetric (`owl:equivalentClass`, `owl:equivalentProperty`, `owl:disjointWith`,
   `owl:propertyDisjointWith`, `owl:inverseOf`, `owl:sameAs`). A term a triple only names
   (another term's parent, domain, range, type, restriction filler or annotation value, or
   its predicate) is not changed by it: a new subclass or a new property pointing to a used
   term leaves that term unchanged (#250). A blank-node axiom (a restriction, a list) is
   about the named terms it hangs from and the symmetric ends of its statements; an n-ary
   axiom (`owl:AllDisjointClasses`, `owl:AllDisjointProperties`, `owl:AllDifferent`) is
   about all its members; an `owl:Axiom` annotation is about its `owl:annotatedSource`; an
   axiom that hangs from no named term is about every term in it.
   - `removed`: declared at the base, not at the head; `renamed` when a term declared only
     at the head has the same label (ignoring case) — reported with `renamed_to`.
   - `added`: declared at the head only.
   - otherwise one or more of: `signature_changed` (a changed triple about the term with
     `rdf:type`, `owl:inverseOf`, `owl:propertyChainAxiom`, `owl:equivalentProperty`,
     `owl:disjointWith`, a blank-node axiom about it: cardinality, value and datatype
     restrictions, or a domain or range that admits less), `hierarchy_changed` (its own
     `rdfs:subClassOf`, `rdfs:subPropertyOf` or `owl:equivalentClass` to a named term
     changed; a merge shows as the merged term removed), `label_changed` (its wording:
     labels `rdfs:label`, `skos:prefLabel`, `skos:altLabel`, `skos:hiddenLabel`, OBO's
     alternative term; notes `skos:note`, `scopeNote`, `editorialNote`, `historyNote`,
     `changeNote`; `skos:example`; `dcterms:description`), `definition_changed`
     (`skos:definition`, IAO definition, `rdfs:comment`, which many ontologies use as their
     definition), `other_changed` (also `owl:deprecated`). The stored name `label_changed`
     predates notes counting as wording.
   - A wording change tells nothing that uses the term: it has no level, raises no finding,
     and the term keeps its own review section from the diff. A definition, type, axiom,
     domain, range or hierarchy change keeps its level below. One list of these properties,
     in `ontology/model_graph.py`, also decides ADR-0028-D2's editorial class.
   - A domain or range is compared by what it admits: each `rdfs:domain` (or `rdfs:range`)
     statement admits a named class or the named classes of an `owl:unionOf`, several
     statements all hold, and any other class expression equals only itself. A head that
     admits everything the base admitted (a wider union, a superclass by the head's named
     `rdfs:subClassOf` statements, `owl:Thing`, a statement dropped) is no change; anything
     else is `signature_changed`, whether or not the compared graphs declare the property.

   The version bump of an ontology module (ADR-0033) reads the same term changes of that
   module alone, so a widened domain or a new subclass of a kept term proposes a minor
   version, not a major. A widening that rests on a superclass another module states still
   proposes a major one: the module alone does not know it.
2. **Connected items** at the head and the terms each uses (IRIs outside the W3C and SKOS
   vocabularies):

   | Kind | Terms it uses |
   |---|---|
   | `few_shot_example` (first, FR-VERSION-5) | every IRI of its output graph |
   | `competency_question` | every IRI of its SPARQL: `<…>` and prefixed names of declared prefixes, outside strings and comments |
   | `shapes` | every IRI of the shapes graph |
   | `label_list` | the labels' `ontology_terms` |
   | `ontology_module` | every IRI of its graph, except for terms its own change changes (by the rule above, so a term it only newly points to stays used) |
   | `prompt` | touched terms whose full IRI occurs in its text |
   | `step`, `workflow` | connected *through* what they pin: a step whose prompt is connected, a Workflow whose step is; reported with `via` |

   Annotations join when they are items (Q-43).
3. **Check regressions.** A check that passed at the base and fails at the head (by the
   item ID of its check ID, or the consistency IDs). The base is checked once per change
   set and stored as a check run of the change set at the base commit, when the change set
   touches an ontology module, shapes or a few-shot example, or when R-3 compares a head
   that has shapes violations with it (the same run).
4. **The rules** from configuration (below).
5. **Limits:** at most `maximum_listed_conflict_findings`; counts stay complete.

**Findings.** One per (connected item, touched term it uses), with the term's change kinds,
the level (the most severe of its kinds' levels), the item's `VersionRef` at the head and,
for steps and Workflows, `via`. A touched term no item uses gets one finding with the
`unused_term_changed` level and no item. A regression gets one finding of kind
`check_regressed` with the check ID. Findings are sorted by level, then item kind in the
table's order, then name.

**Accepted results** (#247). Other modules' work that uses a touched term is listed beside
the findings when the review is read, not stored with the run. Module D answers through
B's `TermDependentSource` port (`api/knowledge_impact.py`, registered on the impact
service like its corpus `DependentSource`): each lineage's accepted head whose statements'
classes and properties, or whose labels' terms, include a touched term. Each gets one
dependent finding per touched term it uses, at that term's level by the run's rules, and
links to the result. A touched term a result uses is no longer listed as unused. Queuing a
re-check of these results needs a stored form that is not decided yet; nothing is queued.

**Rules as configuration** (§6.10: "configuration, not code"). Section
`[content.conflict_rules]`; each run stores the rules it used (`rules_version` and every
level), so a run says what produced it (NFR-4):

| Setting | Default | §6.10 example |
|---|---|---|
| `rules_version` | `default@2` | a name teams change when they tune the levels |
| `term_removed`, `term_renamed` | `conflict` | a used class removed or renamed |
| `term_signature_changed` | `conflict` | a domain, range, cardinality or datatype changed |
| `check_regressed` | `conflict` | an item that passed SHACL or a question before now fails |
| `term_hierarchy_changed` | `check` | the superclass of a used class changed; split or merged |
| `term_definition_changed` | `check` | a definition of a used term changed |
| `term_other_changed` | `check` | any other change to a used term |
| `term_added` | `info` | a new term an item already uses |
| `unused_term_changed` | `info` | new terms nobody uses; comment changes on unused terms |

Levels are `conflict` (review needed), `check` (look at it), `info` (no action). Per-project,
versioned rule items are a later option (Q-68).

**Record** (`content_conflict_checks`): ID, change set, head (`CollectionVersionRef`),
base commit, time, rules, term changes, findings (bounded), counts per level, whether a
base check run was available. The review shows the latest run for the head; a run never
moves to another head.

### R-6 · Few-shot examples become an item kind

Content D-8 left their slot open "until their milestone needs them"; M5 does, because
examples are what a data model change conflicts with first (FR-VERSION-5, Johannes's review:
"that mostly applies for the fewshot examples").

```
few-shot-examples/<shard>/<item id>.json      dmw-few-shot-example/1
```

```json
{
  "format": "dmw-few-shot-example/1",
  "input_text": "Gerold Erdacht, monk of the fictional abbey of Sonstwo.",
  "item_id": "0192f0c1-…",
  "name": "Monk in an abbey",
  "notes": "",
  "output_turtle": "@prefix ex: <http://example.invalid/fictional#> .\n\nex:gerold a ex:Monk ;\n    ex:livesIn ex:sonstwo .\n",
  "source": null,
  "tags": ["people"]
}
```

- `input_text` (1 to 100000 characters) is the text the example shows; `source` optionally
  names where it came from as a `SegmentRef` or `VersionRef` (NFR-16).
- `output_turtle` is the expected output graph, stored in canonical Turtle like D-9 (no
  header), so equal graphs give equal bytes. Rejected like any RDF upload
  (`rdf_syntax_invalid`).
- Canonical JSON (D-4). The diff lists changed fields; the conflict check reads the output
  graph's IRIs.
- **Checked as data:** every example's output graph joins the check request as data
  (D-13's "examples join as data when they exist"), so shapes and competency questions see
  them, and an example that a data model change makes fail shows as a regression.
- Rendering examples into prompts (a selector) is not built yet (Q-69).

### R-7 · Comments and issues on any item (FR-VERSION-6)

A **subject** names what is discussed, in one of five forms:

| Kind | Value | Example |
|---|---|---|
| `change_set` | change set ID | the review as a whole |
| `item` | item ID (any project item or corpus document) | an example, a Workflow, a document |
| `ontology_term` | IRI | a class, across versions |
| `thread_entry` | `ThreadEntryRef` | entry 12 of a Thread |
| `collection_version` | `CollectionVersionRef` | data model version 7 |

- **Comment:** ID, project, subject, optional issue, optional `at_version` (the
  `VersionRef` or head the author looked at), optional context change set (the review it
  was written in), author, time, Markdown body (1 to 10000 characters). Append-only in the
  MVP; editing and removal follow Q-47's answer.
- **Issue:** ID, project, subject, title (1 to 200), state `open` or `resolved` through
  the state machine below, revision (conditional writes), opened by and at, history of
  `{event, actor, at, reason}`. Its discussion is the comments carrying its ID.
- **Who:** writing needs `comment` in the project; reading needs `read_project`. Resolving
  and reopening need `comment` as well (least committal; Q-70). A discussion on a Thread
  entry also needs the Run itself, to read and to write: another's Run needs
  `read_others_runs`, unless the reader started, hosts or wrote in it
  ([threads.md](threads.md#provided-interface), `RunVisibility`). To anyone else its comments,
  issues and their pictures answer as if they did not exist, in every list and in the agent
  tool `read_change_set`.
- **Scope check:** a subject must belong to the project: a change set or item by its
  collection's project, a term trivially, a Thread entry by its Thread's project (asked of
  module C by the API), a version by its collection.
- **The review's discussion** is every comment and issue whose subject is the change set,
  one of its touched items, one of its touched terms, or an entry of its origin (R-8). So
  "a comment on an ontology class is visible from the class and from the review"
  (FR-VERSION-6's criterion).

```mermaid
stateDiagram-v2
  [*] --> open: open
  open --> resolved: resolve
  resolved --> open: reopen
```

### R-8 · Save as Workflow (FR-WF-3, workflows W-12)

From a Thread, a participant picks entries on its path and DMW proposes a Workflow built
from them as one change set, for review like any other.

- **Input:** the Thread, `saved_at` (an entry number on its path), a name and description,
  and the picked entries in path order, each with its `key` (optional) and `start`
  (`automatic` or `on_request`, required: W-7) and `keep` (optional: names of the step's
  inputs, never values; none by default). An entry is a `turn_requested`, or a
  `tool_turn_requested` with a step, that finished `completed`, or a `human_step_requested`
  that was answered, at or before `saved_at`.
- **Steps:** a step turn, tool step or human step pins the step version it ran (`versions_used.step`,
  or the request's step), once the project may name it; otherwise `resource_not_found`. A `reply` turn (free conversation, FR-WF-4) becomes a new
  `prompt` whose text is the messages the turn covered, in order, with `{` escaped before
  placeholder names (W-2), and a new agent `step` pinning it: text output, the turn's DMW
  tools, `session: thread`, compaction `none@1`, capabilities `text`, and `tools` if it
  had tools; nothing else is assumed. This is W-12's "save as step".
- **Keys:** the given key, else the step key the turn ran under, else one derived from the
  step name, made unique.
- **Input bindings** come from what each turn actually used: a placeholder filled from an
  input entry (`versions_used.placeholders[].input_entry`) binds the step's slot to the
  picked step that produced that entry (an agent's `step_output` → `result`, a tool step's →
  the output's own name, `turn_finished` → `answer`, `human_input` → the part the slot
  accepts). A tool step's input binds to the part its run read, as the runner read it on the
  path before the request.
- **Open inputs:** An input of a picked step that no picked step fills is left open. A
  required one that its step gives no default for becomes an input of the Workflow (W-7). An
  input no person can give at the start is refused, not asked for: a review's subject, the
  release that a part of it continues, a slot that takes no value, and a ranking that picks
  few-shot examples, whatever else reads it. So is a required slot whose step declares its
  input optional without a default. Where its maker is not picked, the proposal fails with
  `definition_invalid`, and nothing is written. The Workflow stores its inputs only where a
  required slot is open or a value is kept, at most 60 (`invalid_value`, rule
  `too_many_inputs`). A built-in tool that acts on a person's answer,
  such as a merge, a release or the run of a confirmed plan (`ANSWERED_INPUTS`), is saved only
  wired to the person's step that gave it, else refused with `invalid_value`; so is one whose
  step names a fixed item there.
- **Kept values (PRV-198):** a value a picked step was given, by a person or by the default of
  the Workflow its Run followed, becomes the new Workflow's default of that input only where the
  pick's `keep` names it. The server reads it from the entry's own request. It can be kept where
  it is one text, choice, number, yes or no that fits a slot or a tool's parameter and differs
  from the step's own default. A text is not blank, has at most 80 characters on one line, and
  holds no record's ID and no known form of key. Not kept: a value an entry filled, one that
  needs an entry or a person's answer, and one for a required slot whose step declares its input
  optional without a default. Any other name is refused with `invalid_value`, which says the
  entry and the input, never the value. Every other filled input is wired, open, defaulted or
  refused as above.
- **Links:** the Workflow's `derived_from` is `<thread>#<saved_at>` (W-7). The change set
  records its **origin**: the Thread entry refs it was saved from, shown in the review and
  used for its discussion (R-7). Pinned versions keep the Thread's exact versions (NFR-16).
- **Where:** module C collects the path and builds the edits (pure:
  `saved_workflow_edits(path, picks, step definitions)`); module B proposes them. Permission:
  `propose_change` in the Thread's project.

### R-9 · The review list

`GET /projects/{project}/reviews?view=` with views `open` (open or sent back),
`to_review` (open, and the caller curates a touched item without a current-head approval of
their own) and `merged` (recently merged, newest first). Each row: change set, state,
head, proposer, opened and last decision time, check status, whether that status leaves the
process graph out (`process_graph_not_checked`), conflict counts per level, and
how many touched items still need an approval.

## Provided interface

Additions to `dmw.content` (same conventions as [content.md](content.md#provided-interface)):

| Service · operation | Input | Output | Errors |
|---|---|---|---|
| `reviews.review_view` | change set, caller's covered items | `ReviewView`: change-set view, conflict check, decisions, summary, open findings, origin | not found |
| `reviews.decide` | change set, kind, reviewed head, covered items, comment, actor | `ReviewView` | `review_decision_stale`, `illegal_state_transition`, `invalid_value` |
| `reviews.merge` | change set, reviewed head, covered items, acknowledgement, actor | `ReviewView` | `review_decision_stale`, `review_approvals_missing`, `merge_blocked_by_inconsistency`, `merge_blocked_by_shape_violations`, `review_acknowledgement_required`, `change_set_merge_conflict` |
| `reviews.list_reviews` | project, view, caller, coverage function | `ReviewListing` | `invalid_value` |
| `conflicts.run_conflict_check` | change set | `ConflictCheckRun` for its head | not found |
| `discussions.comment` · `open_issue` · `resolve_issue` · `reopen_issue` | project, subject, text, actor; expected revision | `Comment`, `Issue` | not found, `content_version_conflict`, `illegal_state_transition` |
| `discussions.discussion_of` | project, subjects | comments and issues, oldest first | `invalid_value` |
| `threads.workflow_saving.save_offer` (module C) | Thread | `SaveOffer`: the entry the save is made at, and every entry it accepts as a step, each with the inputs the Workflow would ask for and the values it was given, those a save can't keep by name only (R-8) | not found |
| `threads.workflow_saving.save_as_workflow` (module C) | Thread, picks, name, actor | `SavedWorkflow`: change-set view, steps with keys and pins, created items | `invalid_value`, `definition_invalid`, not found |

HTTP, all behind module A's session:

| Route | Needs |
|---|---|
| `GET /content/change-sets/{id}/review` | `read_project` |
| `POST /content/change-sets/{id}/decisions` `{kind, reviewed_head, comment}` | `review_change` on at least one touched item |
| `POST /content/change-sets/{id}/merge` `{reviewed_head, reason, acknowledgement}` | as above; R-2 decides |
| `POST /content/change-sets/{id}/conflict-checks` | `propose_change` |
| `GET /projects/{project}/reviews?view=&limit=` | `read_project` |
| `GET /projects/{project}/discussion?subject_kind=&subject=` · `GET /content/change-sets/{id}/discussion` · `GET /projects/{project}/issues` · `GET /issues/{id}/images/{image}` | `read_project`; on a Thread entry, also its Run (R-7) |
| `POST /projects/{project}/comments` · `POST /projects/{project}/issues` | `comment`; on a Thread entry, also its Run |
| `POST /issues/{id}/resolve` · `/reopen` `{expected_revision, reason}` | `comment`; on a Thread entry, also its Run |
| `POST /threads/{thread}/workflow-saves` | `propose_change` |
| `GET /threads/{thread}/workflow-saves/candidates` | `read_project`, and its Run (R-7) |

## Required interfaces (ports)

| Port | Provider | Smallest interface |
|---|---|---|
| `ReviewDecisionRecords`, `ConflictCheckRecords`, `CommentRecords`, `IssueRecords` | MongoDB adapters over the kernel's `DocumentCollection` | insert; list by change set or subject; latest for a head; conditional replace on revision |
| Curator coverage | module A, through the API | `can(principal, review_change, item)` per touched item |
| Thread path | module C's reads, inside module C | the path's entries up to an entry |

## Invariants

1. A decision names the exact head it was made on; only decisions on the merged head
   count for the merge.
2. A merged change set has, for every touched item, an approval or the merge by one of its
   curators, both on the merged head.
3. No merged head fails a consistency check. A merge with other open findings at its head
   carries an acknowledgement naming the exact runs.
4. A conflict check run names its head, base and rules; it never moves to another head.
5. Comments, decisions and conflict check runs are never changed; issues change state only
   through their state machine, conditionally on their revision.

## Configuration

`[content]`: `maximum_listed_conflict_findings` (2000), `maximum_comment_characters`
(10000), `maximum_listed_discussion_entries` (500). `[content.conflict_rules]`: the
table in R-5. The four-eyes rule of R-2 is a project setting owned by module A
([accounts.md ST-2](accounts.md#st-2--what-is-applied-today-and-the-seams)); the API
hands B the resulting fact per request.

## Testing

Offline: term-change classification and levels for §6.10's examples (a renamed class used by
an example and a question → conflict; a changed superclass → check; an unused new class →
info); the SPARQL term scanner; `review_summary` and the merge rule; the few-shot example
format. With MongoDB (`test_m5_*`): merge needs every touched item's curator; stale
decisions are rejected; the acknowledgement is required and recorded; comments on a term
show in the review; save as Workflow produces pinned, valid definitions linked to entry
refs.

## Open points

Q-40, Q-41 and Q-67 to Q-70 are decided; see [open-questions.md](../open-questions.md).
Track unbuilt parts as implementation work, not open policy.

## As built in M5

Security follow-up (2026-10-20): the four-eyes rule covers tools and skills with any
non-Markdown bundled file, checked at both the base and head. Text-only skills retain
ordinary coverage. Review details, lists, recorded approvals and merge use that same
classification.

- **Server:** `dmw.content.reviews` (domain types, pure rules), `dmw.content.conflicts` (domain types,
  term changes, SPARQL term scan, item usage, findings, the checker),
  `dmw.content.discussions` (domain types), services `reviews.py`, `discussions.py`,
  `check_runs.py`; MongoDB adapters in `dmw.content.persistence`; few-shot examples in
  `dmw.content.project.few_shot_example_files`; save as Workflow in
  `dmw.threads.workflow_saving` (pure `planning.py`, `service.py`). Routes:
  `dmw.api.routes.content.reviews.reviews`, `discussions`, `workflow_saves`. The M2 routes
  `/send-back` and `/scrap` are gone; decisions replace them (R-1).
- **Web app:** `/reviews` (open, waiting for you, recently merged; the Reviews sidebar lists
  what waits for the user), `/reviews/<change set>` (cards per changed item with triples in
  plain language, conflicts by level with links to the items, checks, discussions per change
  set and per item, decisions, merge with acknowledgement), `/items/<item>@<version>` (any
  item with its discussion), the discussion panel on the ontology term route, and "Save as
  Workflow" in a Thread's actions. Page state is a pure reducer
  (`features/reviews/state/reviewPageState.ts`).
- **End to end (2026-10-19, fictional data):** Bo proposed renaming a class that a few-shot
  example and a competency question use; the review showed both as conflicts; Ada requested
  changes, Bo fixed the question and resubmitted, Ada merged with an acknowledgement of the
  remaining example conflict; a Thread's reply turn (answered by a fake connector) was saved
  as a Workflow, reviewed and merged into the library.

- **Curation (2026-10-21, built provisionally, awaiting acceptance):** the review page is
  [curation-ui.md](curation-ui.md)'s three panes over review units, with per-unit marks
  (`content_review_marks`) and candidate proposals (`content_term_candidates`); see its
  As built. R-3's open findings also count open possible duplicates at or above
  `[content.candidates] review_threshold` (`open_candidate_count`), so a merge needs their
  resolution or the acknowledgement. A merge decision may carry a release note and a
  version label (`major`, `minor`, `patch`: v1's publish dialog), stored with the decision
  (`release`); the merge reason stays the record. M5's browser-only "looked at" is gone;
  marks replace it.
- **Defaults of a process schema:** the review of a new process schema or a next version lists, in its overview and
  in the item's part, each input default the change adds, changes or removes: the input's label, then the value, or
  the value before and after. Values are shown whole, yes and no in words, an item by its name (`FieldChangeList`,
  `named`). Without such a change there is no list.

## Carry-over

None. The v1 merge review (`legacy/dmw/datamodel-workflow/frontend/src/components/ontology/review/`:
per-entity cards, an open-decisions counter, "next unresolved", blocking conflicts) is the
design evidence for the review page (UX-25); no code is carried (Q-38 stays open).

## As built: impact findings at a corpus merge (M3-3, 2026-10-21)

Built provisionally, awaiting acceptance. A corpus change set's impact report
([content.md](content.md#as-built-impact-acknowledgement-and-decisions-m3-3-module-b-2026-10-21))
joins its review: changed or removed anchors at the reviewed head need an
`impact_acknowledgement` with a note, recorded with the merge. After the merge, curators decide
per finding, with one bulk decision for the unchanged and moved ones.

### As built: browser corpus review (M3-9-C6, 2026-10-25)

The import proposal page shows the impact report, explicit acknowledgement, merge and
bulk carry-forward. An empty result means no accepted saved-run evidence was found on
changed documents; it does not establish that expected saved runs exist.

These existing synchronous routes have a ten-minute browser deadline and elapsed-time
feedback. A submitted mutation stays disabled across reloads. After an uncertain answer,
the browser reads the proposal and impact state; it never automatically sends the mutation
again. Completion is shown only when the server confirms the merge or every originally
selected bulk finding has a carry-forward decision. This is not durable progress across
server restarts.

The bulk path skips entire mixed result groups and lists them for individual attention.
Every decision **the bulk path records** has its completed carried revision/proposal.
Manual per-anchor decisions retain their staged semantics: a result revision is made only
when all affected spans carry forward. Apply precedes recording; result retries use the
original result and corpus change set as their identity.

Carried few-shot examples of one corpus change set share one keyed proposal. A manual
decision carries only the examples it names. A retry or a later carry, by any curator,
commits only the examples the open proposal lacks, under the requesting curator's name.
Once that proposal is merged or scrapped, the next carry opens a new one keyed after it.
Simultaneous first requests by different curators on separate server instances can still
reserve two proposals because existing keys are scoped to author. The running content
module refuses concurrent manual/bulk decisions on the same corpus change set with
`content_version_conflict` (409); its guard covers selection, application and recording and
releases on failure. It is not a distributed lease. No new deduplication records or
cross-author uniqueness was added.

## As built: the merge record says what happened (2026-10-26, app audit)

After a merge that nobody approved separately, the record read "Approved by the curators."
The web app sent that sentence as the merge reason whenever the curator typed none. With
`creator_curates`, the proposer's merge is the only approval (R-2), so the sentence stated
a fact that did not happen.

- The merge reason is the curator's own and required (FR-VERSION-3: each outcome with its
  reason). The API refuses a missing or blank `reason`, like the comment of a request for
  changes or a scrap. The form asks "Why merge this version?" and sends what the curator
  typed; there is no default reason, since a default would state who approved.
- Each merge decision in the review carries `merge_approvers`: who approved exactly the
  merged head before the merge, in order, derived from the append-only decisions (R-4).
  It is empty when the merge was the merging curator's only approval, and `null` on other
  decisions.
- The web app words the record from it: "Merged by X …, without a separate approval", or
  "…, after approval by A and B", in English and German.

The approvers say who, the reason says why; both are recorded. Who may merge their own
change is a project permission setting (Johannes, D3); it does not change the reason
requirement.

## As built: reviews are answered in Threads (ADR-0026 slice 2, P3, 2026-10-27)

A change set's review is a step of a Workflow run in a Thread
([threads.md](threads.md#as-built-change-set-reviews-in-threads-adr-0026-slice-2-p3-2026-10-27)).
The rules here stay module B's: decisions on exact heads (R-1), coverage and four eyes
(R-2), consistency and acknowledgements (R-3). What changed in B:

- `merge_admission` runs the merge's own checks without writing, so a Thread's merge answer
  is refused for the same reasons as a merge; `merge` asks the change set's state machine
  first and records no merge decision it cannot carry out.
- Each change set has at most one review subject, the Thread step that decides it. The
  review view and every review-list row name it.
- `REVIEW_OUTCOMES` names the transitions that are a review's outcome; B publishes
  `ChangeSetOutcomeRecorded` for them.
- The decide and merge routes act through the review subject's step where one exists.
- A merge run by a Thread's built-in step carries its claim's fencing token (ADR-0026-D5,
  2026-10-27). The change set keeps the newest token admitted for an effect on it
  (`effect_fence`). The step has it admitted before A's coverage is asked. `merge`
  refuses an older token with `content_version_conflict` (`reason: stale_fencing_token`)
  before it records the decision and before the Git merge. The record's write,
  conditional on its revision, refuses it after. Merges a person asks for through the
  routes carry no token.

## As built: a merge waits for the items it keeps up to date (ADR-0044, 2026-11-03)

Johannes, 3 Nov 09:42: "The update all the parts that depend on ontology together would make
most sense"; shape A and ADR-0044 accepted at 12:14
([his words](../sources/johannes-intent-2026-10-27-frontend.md)).

- **The rule.** A merge that changes a maintained item, its declaration or what its step reads
  must leave the item fresh: `merge_blocked_by_maintained_items` (409), and no acknowledgement
  overrides it. An item already out of date on the target, which the merge leaves alone, does not
  block it.
- **Judged on what lands.** The rule is asked on the tree the merge makes, at the target head the
  merge then moves from (`MaintainedItemService.require_mergeable`, through the one merge admission,
  `merge_admissions.py`). So every merge path is under it: a person's, a Run's merge step, a system
  change, a seed's replay.
- **The details** name each item: its role, item, step, state (`stale` or `unbuildable`), the
  problem where it cannot be built, and the `fix`: `rebuild` (the change set's rebuild has not run,
  or failed), `update_from_main` (fresh at the reviewed head, out of date only on top of `main`) or
  `change_declaration` (its step, a source or its item cannot be built).
- **Only the rebuild writes a maintained item** (`maintained_item_edited`, 409, for any other edit;
  `built` is left out of every other write).
- **The review shows it before anyone merges.** The review's merge blocks carry the same
  evaluation against `main` as it is (`maintained_items`, `maintained_cycle`;
  `MaintainedItemService.blocks_now`), and the web app lists each item with its state and fix.
- **The rebuild runs by itself** in module C, on the PC of the change set's host
  ([threads.md, As built](threads.md#as-built-maintained-items-rebuild-by-themselves-adr-0044-2026-11-03)).
- **Update from main** (module B, `ProjectChangeSetService.update_from_main`): merges `main` into
  the change set's branch item by item, at the head the caller saw. Where both changed a
  maintained item, `main`'s side is taken and the runner rebuilds it; any other conflict refuses
  as a merge does today.
- **Unkept artifacts** get a finding, not a block: the conflict check names each artifact no
  bindings maintain whose `derived_from` names an item the change set changes
  (`derived_source_changed`, level `check`).
- **The person's actions** sit with the fix that names them on the review: "Rebuild on my PC"
  and "Update from main". Both are actions of the rebuild's Run in module C
  (`POST /api/change-sets/{id}/maintained-rebuild/host` and `…/update-from-main`), not content
  write routes (ADR-0026-D6). They need `propose_change`, as committing does (built
  provisionally, awaiting acceptance).

## As built: pictures on a problem report (F13, 2026-11-19)

Johannes, 19 Nov 09:48: "i would like this form to also take screenshots and be able to link to
elements on the platform so that its possible to better report bugs". This is the screenshots
half. The store is the orchestrator's decision on his delegation of 19 Nov 15:27, which he may
reverse; the transport is option B of the same day.

- **Store:** `content_discussion_images`, one document per picture: `_id` (DMW's own ID, the
  only name it is stored and served under), `project_id`, `issue_id`, `uploaded_by`, `at`,
  `media_type`, `content`, `sha256`. Additive: no stored issue or comment changes, so no
  migration. A savepoint (ADR-0027) holds it with the database; a project checkpoint
  (ADR-0042) holds Git only and leaves it out, as it leaves out issues. A project's purge
  will erase it with the rest of module B's data, which has no purger yet
  (`UNPURGED_PROJECT_DATA`).
- **The rule:** a picture is PNG, JPEG or WebP by its first bytes, never by its name or
  declared type (no SVG), and at most 2 MB: the kernel's one rule (`dmw.kernel.images`), which
  a person's picture (F14) uses too. At most 5 per issue (`MAXIMUM_IMAGES_PER_ISSUE`), held
  even for two sent at once: one past the limit is taken back.
- **Routes.** `api/routes/content/reviews/problem_reports.py` holds the problem report's writes
  and nothing else: `POST /api/problem-reports` (moved there unchanged: same path, body and
  answer), `POST /api/problem-reports/{issue_id}/images`, which takes one picture as the raw
  body, read only up to the limit (`dmw.api.pictures`, shared with the avatar), from the one
  who reported it, and `DELETE /api/problem-reports/{issue_id}/images/{image_id}`, for the one
  who added it or whoever holds `manage_installation`: in the installation's own project no
  project permission changes anything (ADR-0037 D5), so "an administrator" is the
  installation's (built provisionally, awaiting acceptance). Each write is refused for an issue that is not on the installation's
  DMW project. Problem reports have no Run and no subject step, so the one-owner check's
  `write-route` rule names this file as the owner of its writes (the orchestrator, 19 Nov,
  provisional). `GET /api/issues/{issue_id}/images/{image_id}` (`discussions.py`) serves a
  picture to whoever may read the issue, with its own media type, `inline` under its
  ID, `nosniff`, the API's content policy and `private, no-cache`, so a copy is never used
  without asking again whether the reader still may. Every issue body lists its pictures as `images`,
  oldest first, without their bytes.
- **The report itself** is sent first and is complete without its pictures: a picture that
  fails is named in the form and offered again.
- **Web app.** The report form (`features/issueReports/`) takes pictures pasted anywhere in the
  form, dropped or chosen (`FileDropzone`, without its folder button), shrinks each in the
  browser to 1920 pixels on its longer side (`shared/images/pictures.ts`, which the avatar's
  crop uses too), refuses in place one it cannot read or one past 5, and sends them after the
  report; sending again sends only those that did not arrive. An issue shows its pictures as
  small previews that open at full size (`ui/content/ImageStrip.tsx`, in the dialog frame).

## As built: moving dependents' pins (#282, 2026-12-18)

When a change set gives an item a new version, items that pin an older version of it keep that
pin: on 18 Dec RG's extract step still ran the extraction skill's old version after the skill
changed. The review now lists them under "What depends on it", by name, for every open change
set, and whoever may edit the change set moves them with one click ("Move them to the new
versions"). Each gets its next version in the same change set, and each Workflow that runs one
of them moves with it, until nothing changes.

- **One owner for pin moves.** `content/project/pin_moves.py` holds the cascade
  (`repin_to_fixpoint`); the DMW process ontology's upgrade preflight uses it too, and its own
  copy went. What moves is what a run executes (`ReferencePurpose.RUN`) and a bindings
  artifact's library versions; lineage (`derived_from`, `kind_of`) stays.
- **Every older pin moves**, two versions behind as one behind. A skill's exact pin of its
  reference file is a run pin, so a new reference version moves the skill, its steps and their
  Workflows.
- **Routes.** `GET /api/content/change-sets/{id}/dependents` lists the moves on the head the
  change set shows, with the edits that make them (`read_project`); the web app commits those
  edits through the change set's ordinary `POST …/commits` with `expected_head`, refused with
  `content_version_conflict` if the head moved.
- **Built provisionally, awaiting acceptance** (#282's open questions): the move is offered,
  never applied by default, and no pin can be marked to keep.

## As built: taking over new versions from an item's page (2026-12-19)

Johannes, 19 Dec 12:20: "yes we need to be able to have runs also started on the items we want
to take over". An item's page offers "Take over new versions" wherever the planner finds pins to
move at the newest model version: the item's own pins to older versions of items the project
holds, or another item's pin to an older version of it. It prepares a Run of the project's
take-over process schema with the item filled in; nothing changes until the Run's review step
merges.

- **One planner.** `pin_moves.taken_over` plans it with the same cascade as moving dependents.
  The item's own pins move in that item only: another item that pins the same older version
  keeps it. The page reads `GET /api/projects/{p}/content/items/by-id/{item}/take-over`
  (`read_project`); a Run reads the same plan through `ItemUsageService.take_over`.
- **A Run, as making an item is** (F37). The library Workflow "Take over new versions"
  (purpose `take_over_versions`, class `dmwp:TakeOverVersionsWorkflow`) runs the built-in tool
  `take_over_versions@1`, then the review and merge steps "Edit an item" runs. The tool stages
  the moves as a new change set, which `ToolProposals.revise` opens under the Run's key, so a run
  after a stop finds the same change set.
- **Offered only where it applies.** With nothing to move, or in a project whose library predates
  the Workflow, the page shows nothing. Starting the Run follows the tab's decision on starting
  one (`propose_change`). The read is kept per model version and item, so a page visited again
  reads nothing.
- **The import, where the upstream pins follow the item's file.** The same read names that
  repository, and the page offers "Check for a new version": the project's import Run, as the
  Data model page starts it. The Run imports every file the pins follow from that repository.
- **Not offered: items held only in a pinned library.** The planner counts the project's own
  items as current, so a project item's pin to an older library version stays; a library's
  new versions come in through the library update.
- **A pin cycle is refused.** Where items pin each other's versions in a cycle, the cascade
  cannot settle; the read refuses with that reason, and the page shows it.
- **Built provisionally, awaiting acceptance.**
