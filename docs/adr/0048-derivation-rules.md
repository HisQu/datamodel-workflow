# ADR-0048: Derivation rules are items; the derived graph is rebuilt, never stored

- Status: Accepted by Johannes, 9 Dec 2026 16:30 (asked "Accept the new item kind?", he chose
  "Accept"). The new item kind is a store format, which he reserves.
- Date: 2026-12-09
- Deciders: Johannes (proposed by the derivation-rules package, design accepted by the
  orchestrator 9 Dec)
- Requirements: FR-DATA-7, FR-MODEL-2. Detail: [checks.md](../components/checks.md) DR-1 to
  DR-3.

## Context

FCX 0.6.0 (HisQu/Ontology-Development, `core` `a2a083d5`) makes the review status of a content
node derived, never recorded. The SPARQL rule `src/rules/assertion-status.rq` builds it in a
separate derived graph (decision of 4 Dec in the upstream). Daniel's extraction shapes (es 0.6.0,
Rule 2.17) require exactly one derived status per node, and refuse a recorded one. DMW ran no
project rules, so these shapes could never pass, and DMW's views showed no status. Johannes, 9 Dec
15:07: "Pls get all of them addressed and done".

## Decision

1. **The item.** A project binds a derivation rule as an item of a new kind, `derivation_rule`.
   - It is a SPARQL CONSTRUCT in a `.rq` file with a `#` comment header
     (`dmw-derivation-rule/1`).
   - An upstream pin binds one rule file to one item, unchanged.
2. **When the rules run.** They run in the check engine, after the OWL 2 RL closure, in name
   order, with the reasoning repeated until nothing is new.
   - At most eight rounds, within the run's existing limits.
   - CONSTRUCT only: no updates, no blank nodes in templates.
   - A rule error is every closure check's `cannot_run`, naming the rule.
3. **The derived graph** is the closure less the recorded triples. It is rebuilt on every use
   and never stored. Checks on the closure see it, the regest view shows it per result, and a
   dataset export carries it as its own named graph, outside the package's digest.
4. **Recorded-only shapes.** A shapes item may name node shapes that judge the recorded graph
   (`# recorded_shapes:`). This is the item's header, so a pinned upstream file stays
   unchanged.

## Options

1. **A new item kind (taken).** One upstream rule file is one item, pinned unchanged, and plain
   SPARQL.
2. **SHACL-AF `sh:SPARQLRule` in a shapes item.** It needs a focus node (`$this`), which FCX's
   whole-graph rules lack, and RG would have to rewrite upstream files.
3. **A role-bound JSON artifact holding the rules.** A role names one item, FCX ships three
   files, and the text would be copied out of upstream.
4. **RG runs `closure.py` outside DMW.** DMW's checks, views and exports would still lack the
   status.

## Consequences

- **Storage.** Stored items gain a kind and a folder, and shapes headers gain an optional key.
  Files without them keep their bytes.
- **Cost.**
  - Checks with rules reason more than once.
  - The regest view runs the engine once per result, but only for a model version that has
    rules.
  - An export runs it once per export.
- **Engine versions.** Derived triples depend on the engine's reasoner. That is why they stay
  outside the package digest: an engine upgrade cannot make a stored release unreadable.
- **Two values for one node.** A recorded status beside a derived one, with FCX's
  `fcx:hasStatus` functional, makes OWL 2 RL equate the two status values. Rule 2.17 reports
  this. It is FCX's semantics, not DMW's.
