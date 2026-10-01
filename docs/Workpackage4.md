# Workpackage4: Immutable datamodel snapshots and shared cache

## Purpose

Resolve immutable datamodel and contract closures once for retrieval, viewers, checking and publishing. Distinguish editable owned modules from pinned imported vocabularies.

## Dependencies

[WP2](Workpackage2.md)

[3.3 Datamodel versions and imports](refactor_plan.md#33-datamodel-versions-and-imports); [7.4 Short descriptions](refactor_plan.md#74-short-descriptions); [8. Caching](refactor_plan.md#8-caching).

Code owners and verification: [datamodel_snapshots](../src/datamodel_workflow/datamodel_snapshots), [runtime/snapshots.py](../src/datamodel_workflow/runtime/snapshots.py), [tests/fixtures/knowledge/core-catalog.json](../tests/fixtures/knowledge/core-catalog.json).

## Acceptance criteria

- **W4-AC1:** Branches A/B with the same version but different bytes produce different merge/viewer results, both cold and warm.
- **W4-AC2:** A shape-only or CQ-only edit changes closure identity; a config-only edit invalidates the relevant derived result. Identical inputs on API and worker resolve identically.
- **W4-AC3:** A warm read reuses blobs, a 304 preserves the result, and a push/local commit refreshes the next ref lookup. Duplicate webhook delivery is harmless.
- **W4-AC4:** Import cycles terminate; unavailable imports fail explicitly; cache loss changes latency but not output. Old recorded snapshots remain resolvable after branch movement.
- **W4-AC5:** An optional checker consumes the identical pinned closure; missing/mis-mapped
  imports fail instead of falling back to live URLs. Changing its tool/profile invalidates
  derived results without relabelling unchanged source bytes as a different source closure.

Resolve public Linked Data with bounded content negotiation, redirects and alternate representations before freezing exact bytes, canonical provenance and hashes. Distinguish an absent term from unavailable resolution. Checking never performs parser network access or implicit dependency refresh; it receives the recorded closure. Isolate blank nodes between documents, preserve ontology IRIs, restrict edits to owned targets and never publish an unverified branch head. Cache loss affects latency, not identity or correctness.

The shared [Contracts](Contracts.md) and [WorkOrder](WorkOrder.md) apply: one implementation per concept, typed immutable revisions, explicit bounded I/O, thin transports and reused validation/execution/storage owners. Software evidence does not replace human research or release approval.
