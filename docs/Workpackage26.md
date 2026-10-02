# Workpackage26: Versioned corpus editing and preparation

## Purpose

Keep original corpus material immutable while researchers correct text and prepare named derivatives. One corpus revision service owns identities, concurrency, replay and exact source/quote references.

The input is a document corpus. "Lemma" was a historical name for a document entry, not a requirement for linguistic word lemmatisation or a separate processor.

## Dependencies

[WP2](Workpackage2.md), [WP5](Workpackage5.md), [WP9](Workpackage9.md), [WP16](Workpackage16.md)

[3.6 Source preparation and integration](refactor_plan.md#36-source-preparation-and-integration); [Methodological purpose and acceptance](refactor_plan.md#methodological-purpose-and-acceptance).

Code owners and verification: [corpus/service.py](../src/datamodel_workflow/corpus/service.py), [runtime/corpus/repository.py](../src/datamodel_workflow/runtime/corpus/repository.py), [tests/corpus](../tests/corpus).

## Acceptance criteria

- **W26-AC1:** Correct `Petcr` to `Peter`; the new version is visible while the old draft still displays its original exact quote.
- **W26-AC2:** Two editors start at the same revision: one succeeds, the other sees a conflict with both edits preserved for review.
- **W26-AC3:** A repeated save after a lost response creates one revision. A failed save never updates the current pointer alone.
- **W26-AC4:** Appending records does not change existing IDs; identical local IDs in two corpora/projects cannot collide or leak.
- **W26-AC5:** Unicode/CRLF changes, changed segment boundaries and stale quote offsets are covered. Document/segment derivatives and search indexes are tied to the selected source hash.
- **W26-AC6:** A browser correction, next-attempt refresh and reload prove the user flow. No source purge or remote write-back is involved.
- **W26-AC7:** Manual edit, file import and connector refresh resolve through the same corpus read API. Their old revision references and quote spans remain pinned while the current pointer advances.

Represent original, corrected and derived text as immutable revisions with parent/recipe/version/source hashes. Exact old quotes and attempts remain readable; new work explicitly selects refreshed inputs. Reindex only affected derivatives. No source purge or remote write-back; document preparation uses the existing corpus boundary.

The shared [Contracts](Contracts.md) and [WorkOrder](WorkOrder.md) apply: one implementation per concept, typed immutable revisions, explicit bounded I/O, thin transports and reused validation/execution/storage owners. Software evidence does not replace human research or release approval.
