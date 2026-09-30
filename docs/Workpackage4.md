# Workpackage4: Immutable datamodel snapshots and shared cache

Delivery order and completion tracking: [Refactor completion plan](RefactorCompletionPlan.md).

Current execution status and delivery order: [Refactor completion plan](RefactorCompletionPlan.md).
Historical implementation note (not current status): shared Git/Linked Data source, cache and resolver implemented; the six-module
Core review candidate is active locally with read-only resolved dependencies, 2026-09-24.
Official identity/semantic release review and staging webhook delivery remain
acceptance gates; the full package is not yet signed off.
See the [execution record](workpackage4/README.md).
Baseline update 2026-09-23: a bounded read-only six-module preview is delivered;
it does not implement this package's import-closure/cache contract. See the
[integration review](workpackage2/BaselineReview-2026-09-23.md).
Owner: DMW backend, coordinated with ontology module owner.
Original plan mapping: **WP2; snapshot foundation from WP4/WP13**. Workpackage numbers intentionally differ from the draft's WP numbers.

One resolver pins an import closure and all associated contracts. Viewer, merge review and generation share content-addressed inputs without cross-branch cache collisions.

## Dependencies and plan references

Prerequisites: [Workpackage2](Workpackage2.md).
Relevant findings: **R1, R4, R5** in the [implementation review](archive/ImplementationReview-2026-09-22.md#critical-findings).

- [3.3 Datamodel versions and imports](refactor_plan.md#33-datamodel-versions-and-imports)
- [7.4 Short descriptions](refactor_plan.md#74-short-descriptions)
- [8. Caching](refactor_plan.md#8-caching)

## Code and test entry points

Links identify implemented modules and retained compatibility boundaries.

- [github_io.py](../src/datamodel_workflow/github_io.py) — File/ref loading and requests_cache.
- [ontology_refs.py](../src/datamodel_workflow/ontology_refs.py) — Ref metadata and byte hash.
- [ontology_identity.py](../src/datamodel_workflow/services/ontology_identity.py) — Single-file resolver to evolve.
- [ontology_viewer.py](../src/datamodel_workflow/services/ontology_viewer.py) — Viewer cache consumer.
- [ontology_merge_review.py](../src/datamodel_workflow/ontology_merge_review.py) — Caller-owned merge graphs; the version-only cache has been removed.
- [annotation_labels.py](../src/datamodel_workflow/annotation_labels.py) — Labels read from the explicit guideline ref.
- [source.py](../src/datamodel_workflow/datamodel_snapshots/source.py), [content_cache.py](../src/datamodel_workflow/datamodel_snapshots/content_cache.py), [resolver.py](../src/datamodel_workflow/datamodel_snapshots/resolver.py) — Verified source reads, shared Mongo cache and reproducible closures.
- [linked_data.py](../src/datamodel_workflow/datamodel_snapshots/linked_data.py), [http_rdf.py](../src/datamodel_workflow/datamodel_snapshots/http_rdf.py) ? Bounded discovery, exact IRI definitions and anonymous public RDF retrieval.
- [test_snapshot_linked_data.py](../tests/datamodel_snapshots/test_snapshot_linked_data.py), [test_linked_data_consumers.py](../tests/knowledge/test_linked_data_consumers.py) ? Transitive replay and enforced read-only dependencies.
- [snapshot routes](../src/datamodel_workflow/routes/datamodel_snapshots.py), [push invalidation](../src/datamodel_workflow/routes/github_webhook.py) — Authenticated adapters; source selection stays server-owned.
- [github_annotation.py](../src/datamodel_workflow/routes/github_annotation.py) — Guideline/label API.
- [test_github_io_contract.py](../tests/github/test_github_io_contract.py) — GitHub behavior.
- [test_viewer_ontology.py](../tests/ontology/test_viewer_ontology.py) — Viewer behavior.
- [test_github_ontology_ref_endpoint.py](../tests/github/test_github_ontology_ref_endpoint.py) — Ref endpoint contract.

## Implementation steps

Use Daniel's selected Core module layout as the baseline. Finish explicit ontology
IRI/import mappings and fixed external source versions before activating its full
closure. This brings forward only original WP13's identity/layout work; it does
not reopen source selection or wait for full merge UI work.

1. Resolve branch/tag names to a commit before loading any files. Build a sorted manifest of module IRIs, import edges, source repository/path/commit/blob hashes, TBox/shapes/CQ hashes and associated guideline/label hashes. Hash canonical manifest bytes; avoid hashing unstable RDF serialization.
2. Handle repeated/cyclic imports with a visited set. Resolve external import and schema-term IRIs through the bounded Linked Data source boundary below; explicit source mappings remain available for non-dereferenceable sources. RDF parsers never perform network access.
   Parse module documents separately, including distinct blank-node scope, and
   test that processing preserves class/property IRIs. The reviewed Lotta example
   in the integration review parses before and after while changing every class
   namespace; syntax and triple counts alone cannot detect this failure.
3. Implement one shared cache store for API and worker, choosing Mongo-backed metadata/content or a shared disk store according to deployment. Define atomic population, integrity checks and cache-miss equivalence.
4. Key derived results by all inputs: closure plus builder/config versions; validation also needs ABox, CQ fixtures and policy; rankings also need query and accepted-example/co-usage revision. For short descriptions include referenced labels/config, not only the term's own triples.
5. Use conditional ref resolution, authenticated push invalidation and local write invalidation. Pin historical runs even if a tag moves; flag a moved release tag instead of silently changing history.
6. Move viewer and merge target reads to the resolver. Load annotation labels and guidelines from the selected new-baseline snapshot. Retain a response adapter only for an identified current consumer; pre-refactor version compatibility is not required.
7. Allow clearly marked stale immutable reads when GitHub is unavailable; never publish against an unverified current head.

For the [optional pilot](Workpackage25.md), export the same manifest as local inputs and
a generated ROBOT catalog. Do not add an independent ODK import resolver or configuration
authority. Source `closure_sha256` stays separate from the derived receipt's tool/image,
reasoner, recipe and policy hashes. Snapshot consumers work without ODK.

## Linked Data resolution and ownership amendment (2026-09-24)

The initial Git-only implementation did not retrieve definitions for referenced
vocabularies. An absent definition in that closure is not evidence that the public
term is invalid. Repair the resolver before proposing upstream ontology changes.

- Keep editable Git modules and resolved external schema documents as distinct
  source roles in the same manifest/cache. External definitions are **read-only**:
  they can be referenced, but cannot become generation or publication targets.
  Extensions belong in explicitly owned modules and namespaces.
- Resolve exact term/import IRIs with HTTP content negotiation, bounded redirects
  and publisher-provided RDF links. Separate term identity, ontology identity and
  retrieval URL. A transport redirect does not rename a term; a namespace prefix
  does not assert `owl:imports`. Do not use a vocabulary or term allowlist.
- Freeze original bytes, canonical RDF, hashes, provenance and resolution results
  before checking. Replay recorded snapshots offline. Keep Git source pins and
  existing snapshot identities intact; refreshing dependencies creates new evidence.
- Apply configurable request/document/size/time limits at the source boundary.
  Distinguish unavailable or unsupported representations from an exact term absent
  in a retrieved vocabulary. No parser fetches, Git credentials on public requests,
  or access to private network endpoints through discovered links.
- The checker, retrieval tools and optional ODK adapter consume this same closure.
  Automatically discovered definitions never grant edit authority or supply corpus
  instance evidence. See [WP10](Workpackage10.md) for CQ/SHACL data scope.

Proof required: arbitrary new vocabulary without a code/config vocabulary entry;
exact-term resolution via redirects/alternates; bounded cycles; offline replay;
byte/hash tamper rejection; unchanged historical identities; external definitions
usable in context but impossible to modify through candidate ownership claims.

## Acceptance and verification

- **W4-AC1:** Branches A/B with the same version but different bytes produce different merge/viewer results, both cold and warm.
- **W4-AC2:** A shape-only or CQ-only edit changes closure identity; a config-only edit invalidates the relevant derived result. Identical inputs on API and worker resolve identically.
- **W4-AC3:** A warm read reuses blobs, a 304 preserves the result, and a push/local commit refreshes the next ref lookup. Duplicate webhook delivery is harmless.
- **W4-AC4:** Import cycles terminate; unavailable imports fail explicitly; cache loss changes latency but not output. Old recorded snapshots remain resolvable after branch movement.
- **W4-AC5:** An optional checker consumes the identical pinned closure; missing/mis-mapped
  imports fail instead of falling back to live URLs. Changing its tool/profile invalidates
  derived results without relabelling unchanged source bytes as a different source closure.

Extend existing GitHub/viewer/ref tests with HTTP fakes, plus proposed tests/datamodel_snapshots/test_datamodel_snapshots.py and tests/datamodel_snapshots/test_content_cache.py. Verify webhook/conditional behavior against the actual GitHub App in staging.

## Scope, cleanup and rollout

Delete each old cache after its consumer switches. Do not remove requests-cache from dependencies until the last importer is gone.

Johannes confirmed a clean contract from Daniel's Core baseline onward. Do not
repair missing old-version label files, migrate old generated results, or add
historical compatibility features to finish this package. Already working old
reads may remain during the local frontend transition, without becoming rollout
gates. Reproducibility of newly created refactor-era snapshots is still required.

Keep this slice in the existing refactor PR together with WP5 and the catalogue display correction. Use logical commits and a short review order, not a PR per module. Keep existing consumers on their tested path until this package's acceptance checks pass; switch each consumer once, and never run both generation engines for one user action. Additive storage must remain readable if rollout is paused. Record the exact replacement and rollback boundary in the PR.

## Decisions and external dependencies

Johannes confirmed Daniel's six-file `Ontology-Development/core` set. The starting pin and
verified import gaps are recorded in [CoreOntologyBaseline](workpackage1/CoreOntologyBaseline.md).
Three files lack ontology/import declarations, so their manifest identities are
explicit provisional file identifiers. The FCO import alias and exact external
Git pins are recorded in the [active local catalogue](workpackage4/core-catalog.json).
The shared resolver verifies this closure and replays it offline. Review official
identities and semantics before authoritative release. Coordinate the recorded
snapshot identity with Patrick's independently owned
frontend integration; the current candidate pin does not establish that integration's delivery.

Freeze the production inventory only after the [Core release inputs](workpackage4/CoreReleaseInputs.md) are reviewed. The read-only viewer now presents the same resolved closure as modelling; this is technical inspection, not release approval.

## Architecture alignment (2026-09-24)

Keep ontology/import closure identity separate from corpus revision identity. Exact source, pipeline, prompt and tool-grant revisions must invalidate derived results when they change; importing data never grants module ownership.
See the [backward audit and assigned refactoring](ArchitectureAlignment.md) for current code, owners and required proof.

## Design requirements for this package

- **DRY:** keep one implementation of each rule; reuse existing routines and remove superseded code when its consumers have moved.
- **Industry-standard design:** use established library/protocol contracts, typed boundaries and explicit failure semantics; justify extra abstraction with a current consumer.
- **Full modularity:** organize modules hierarchically by concern. Keep routes thin, algorithms separate from I/O, and control flow shallow; use focused functions instead of deeply nested loops or generic orchestration frameworks.
- **Functional core:** prefer pure transformations with explicit inputs and outputs, and small I/O boundaries where applicable. Rewrite and trim to needed functionality; serve this infrastructure first, generalize through demonstrated reuse.
- **Separation of concerns comes first:** keep call paths short and persisted state minimal, with one authority for each fact. Reuse the existing frontend and UX routines; make user-visible changes deliberate and reviewable.
- **Verification:** apply the [shared completion gate](archive/ImplementationReview-2026-09-22.md#shared-completion-gate), including strict checks on new modules, focused behavioral tests, frontend compatibility where relevant, and a replacement/deletion inventory.

[Implementation map](archive/ImplementationReview-2026-09-22.md#implementation-order) · [Overall plan](refactor_plan.md)
