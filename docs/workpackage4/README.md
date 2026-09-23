# WP4 execution record: pure pinned snapshot builder

Status: first pure manifest/import-closure slice implemented locally for review on
2026-09-23. Workpackage4 as a whole is not complete.

The [snapshot package](../../src/datamodel_workflow/datamodel_snapshots/__init__.py)
accepts caller-supplied module bytes at explicit repository, commit and source paths.
It parses Turtle modules separately, resolves only configured `owl:imports`,
terminates cycles, and returns a sorted manifest plus a caller-owned combined graph.
The manifest hashes exact source bytes, Git blob bytes and associated shape, CQ,
fixture, guideline and label artifacts. Its `closure_sha256` hashes canonical JSON
of the sorted manifest; it does not depend on RDF serialization or blank-node IDs.

Inputs are immutable data models. The builder verifies an expected Git blob SHA
when the caller supplies it and detects conflicting bytes for one repository,
commit and path. The caller must establish that supplied bytes really came from
the named commit. This offline builder does not resolve branch/tag names, fetch
GitHub content, verify a Git tree, or persist blobs. A configured ontology IRI
may lack an `owl:Ontology` declaration; the manifest records that fact without
claiming the module is release-ready.

The builder reuses WP2's `StableId`, `SourcePath` and `TextSha256` types. It also
rejects an `owl:imports` predicate on another subject, so incidental RDF triples
cannot silently expand the closure. No separate RDF import loader or generated
combined-file format was introduced.

## Verification

- `.venv_test/Scripts/python.exe -m pytest -q tests/test_datamodel_snapshots.py`: 22 passed.
- `.venv_test/Scripts/python.exe -m mypy --strict --follow-imports=silent src/datamodel_workflow/datamodel_snapshots`: passed for
  three modules.
- `.venv_test/Scripts/python.exe -m ruff check src/datamodel_workflow/datamodel_snapshots tests/test_datamodel_snapshots.py`:
  passed.

Tests cover ordering independence, exact-byte changes for every artifact role,
cycles, aliases, missing/conflicting imports, Git blob mismatch, blank-node
separation, named class/property preservation and no network/environment startup.
These tests do not establish the WP4 shared-cache or viewer/merge acceptance gates.

## Remaining WP4 gates

1. Agree the production six-module inventory, ontology IRI/alias map, ownership
   boundaries and external import pins with the ontology owner. The candidate
   core pin still has the gaps in
   [CoreOntologyBaseline](../workpackage1/CoreOntologyBaseline.md).
2. Add the GitHub ref-to-commit reader and verify supplied bytes against that
   immutable commit. Implement one shared atomic cache for API and worker, with
   integrity checks, conditional reads, invalidation and historical pin behavior.
3. Key derived results by their complete inputs and migrate viewer, merge target,
   labels and guidelines one consumer at a time. Demonstrate branch collision,
   warm/cold equivalence and stale-read/publish behavior before claiming WP4
   acceptance.
4. Export this same manifest for the optional WP25 offline checker, if selected;
   its tool/policy receipt must remain a separate derived identity.
