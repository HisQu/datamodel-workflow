# Workpackage2: Minimal project context, identities and settings

Delivery order and completion tracking: [Refactor completion plan](RefactorCompletionPlan.md).

Current execution status and delivery order: [Refactor completion plan](RefactorCompletionPlan.md).
Historical implementation note (not current status): implemented and verified locally, 2026-09-22. See the [execution record](workpackage2/README.md) for code, evidence and remaining boundaries.
Owner: DMW backend; MongoDBAPI contract owner.
Original plan mapping: **early parts of WP12 and WP16; D11**. Workpackage numbers intentionally differ from the draft's WP numbers.

Generation and storage receive one explicit project/run context from the beginning. Only the RG configuration and neutral interfaces needed by the first workflow are implemented here.

## Dependencies and plan references

Prerequisites: the technical baseline and inventory from [Workpackage1](Workpackage1.md); its domain evaluation gate remains separate.
Relevant findings: **R2, R3, R6** in the [implementation review](archive/ImplementationReview-2026-09-22.md#critical-findings).

- [2. Target architecture](refactor_plan.md#2-target-architecture)
- [3.1 Concepts](refactor_plan.md#31-concepts)
- [3.2 Project configuration](refactor_plan.md#32-project-configuration)
- [3.3 Datamodel versions and imports](refactor_plan.md#33-datamodel-versions-and-imports)
- [9.2 Data model in MongoDB (D8)](refactor_plan.md#92-data-model-in-mongodb-d8)

## Code and test entry points

The implementation steps below record the 2026-09-22 foundation scope; retired
compatibility names are historical, not current setup instructions. These links
identify the current owners and tests. The [execution record](workpackage2/README.md)
retains the original delivery evidence.

- [application_settings.py](../src/datamodel_workflow/application_settings.py) — Typed application settings.
- [env.py](../src/datamodel_workflow/env.py) — Runtime environment boundary.
- [app.py](../src/datamodel_workflow/app.py) — Composition and startup.
- [branch_storage.py](../src/datamodel_workflow/branch_storage.py) — BranchContext and existing repositories.
- [ontology_refs.py](../src/datamodel_workflow/ontology_refs.py) — Reuse version/ref validation.
- [github_io.py](../src/datamodel_workflow/github_io.py#L45) — Legacy import-time cache creation; pure identity contracts no longer inherit this I/O dependency.
- [ontology_identity.py](../src/datamodel_workflow/services/ontology_identity.py) — Current single-file resolution.
- [api_models.py](../src/datamodel_workflow/api_models.py) — Existing identity aliases.
- [auth.py](../src/datamodel_workflow/auth.py) — Existing authentication and authorization.
- [annotation_spans.py](../src/datamodel_workflow/annotation_spans.py), [annotationSpans.ts](../frontend/src/utils/annotationSpans.ts) — Existing span routines to reuse at the boundary.
- [evaluation_baseline.py](../scripts/evaluation_baseline.py) — Exact source-byte hashes and code-point segment offsets.
- [snapshot service](../src/datamodel_workflow/datamodel_snapshots) — Current pinned ontology preview owner; no new cache subsystem in WP2.
- [ontology files-by-ref route](../src/datamodel_workflow/routes/ontology.py#L877), [test_github_ontology_ref_endpoint.py](../tests/github/test_github_ontology_ref_endpoint.py) — First scoped read boundary and current HTTP regressions.
- [test_application_settings.py](../tests/application/test_application_settings.py) — Settings regression tests.
- [test_generation_request_contract.py](../tests/generation/test_generation_request_contract.py) — Legacy identity compatibility.

## Implementation steps

**WP2 is a foundation package.** It gives each operation an unambiguous address and
resolved configuration: which project, actor, document text and datamodel selection.
The four slices below can be implemented and verified separately in order.
It neither generates the ontology nor translates intent into CQs; that flow is specified
in [IntentCQWorkflow](IntentCQWorkflow.md) and implemented in Workpackage11.

### W2.1: Identity and reference contracts

Define only the immutable project/document/segment references and context fields needed
by the first RG path. A document address includes project/corpus, document/segment identity
and exact text revision/hash. Distinguish a requested branch/tag selector from a resolved
snapshot reference; an unresolved selector must not masquerade as a verified closure.
Reuse OntologyVersionIdentity and the existing alias-conflict rules. Workpackage4 owns
actual import resolution, source bytes and closure hashing; the existing single-file
ontology resolver is not the six-module snapshot implementation.

Reuse requires a small dependency cleanup: ontology_refs currently imports github_io,
which opens a SQLite cache at import time, and branch validation imports branch_storage.
Move the required pure branch/tag/version rules to one owner without I/O side effects and
retain compatibility exports for current consumers. Do not copy the rules or create a
new cache subsystem merely to make the context models importable.

Keep actor/configuration references explicit in the minimal context. When workflow input
references become available, reference the original user message/effective intent revision;
do not duplicate that text in settings or introduce thread/attempt/draft lifecycle models
here. Workpackage5 owns those identities and transitions.

### W2.2: Configuration and settings composition

Add the minimal validated RG configuration: stable project ID, corpus adapter, datamodel
source descriptors and owned namespaces, plus references actually needed by the first
consumer. Keep configuration data separate from installation settings and secrets. Reuse
settings.py/env.py as the composition boundary and inject one resolved pydantic-settings
object into touched paths; add no competing global settings singleton.

Record today's precedence first: env.py loads env.shared without override, then .env with
override, then the HAIU layer. Preserve that behavior for retained legacy consumers through
one compatibility adapter. For new paths, specify explicit nonsecret overrides, process
environment, approved configuration files and defaults in that order; document/test the
intentional difference rather than silently changing existing launch behavior. Resolve
those sources before legacy bootstrap mutates the environment; injecting settings after
that mutation cannot recover the original process values. New paths load settings once,
fail with actionable field errors, and do not read private files at import time.
Validate requirements only for enabled capabilities; a
foundation test must not need future provider or personal-runner credentials.

Use a small static registry for the installed RG corpus adapter. Validate the structure
of future task/prompt references without pretending their later registries already exist;
stage order/executable task validation belongs to Workpackages8/16. No generic plugin loader,
project editor, secret management UI or configurable workflow language is added here.

### W2.3: Scope and the legacy RG boundary

Keep BranchContext and existing branch/version normalization. The current collections and
branch registry are branch-scoped under a global database, not isolated by project. Bind
that legacy adapter explicitly to RG and reject any other project before its I/O. Adding
project_id metadata is not proof of database isolation. Workpackage5 scopes new thread
storage; real second-project persistence and storage renaming remain Workpackages16/23.

Use the existing `GET /api/github_ontology/files/by-ref` as the first scoped source-read
boundary: supply the configured RG project, authenticated actor and requested selector to
one small service; reject unsupported projects before fetching. Move/delegate its existing
file-response helper once, preserving current fields and per-file hashes. Its existing
get_current_user read permission is sufficient; do not silently upgrade it to an editor
role. Avoid branch-list/get helpers as the pilot: they can bootstrap storage on a read.
This read path is not a full closure builder. Prove identity and derived-key separation
using a second fixture project and fake adapter, not a second production database or copied
repository layer. Extend an existing cache-key consumer only if it is touched; shared cache
infrastructure belongs to Workpackage4.

Reuse current authenticated user IDs and global permission checks. A supplied project ID
never grants access. Centralize explicit scope checks for the touched service boundary and
test direct service calls as well as its HTTP adapter. Record current versus proposed
permissions for reads, own threads, team review and publishing; do not implement a new
membership/role framework. New shared-review/publish capabilities remain unavailable until
their policy is agreed in the owning package.

### W2.4: Text identity, offsets and regression evidence

Use exact UTF-8 source-byte hashes and half-open Unicode code-point offsets for the new
core references, matching the evaluation fixtures. Preserve the existing browser UTF-16
contract and convert at that boundary through one named reusable routine where needed.
Do not normalize whitespace, line endings or combining characters silently. Reject stale
text references, invalid spans and UTF-16 positions inside a surrogate pair. Stable segment
IDs and offsets distinguish repeated text; substring matching is not segment identity.

Annotation/segment spans require `0 <= start < end <= text length`, consistent with the
existing routines. An empty document can have no spans; zero-length spans are rejected.
Combining characters count as separate code points, not user-perceived grapheme clusters.

Extend the existing settings, generation-identity and annotation-span tests. Add focused
proposed tests/application/test_project_context.py and shared fixtures only where existing helpers do
not cover the behavior. No model calls, ontology build, ODK, Mongo migration or frontend
implementation is needed to prove these boundaries.

## Acceptance and verification

- **W2-AC1:** Two fixture projects with equal document IDs, branch names and versions have
  distinct reference/derived-key identities. Calling the legacy RG adapter with the other
  project fails before I/O. This is not a claim of live multi-project storage support.
- **W2-AC2:** Existing ontology_identity and loose fields still coalesce on retained paths;
  conflicts fail before I/O. An unresolved branch/tag is never accepted as a resolved closure.
- **W2-AC3:** Invalid YAML, unknown fields/adapters and missing enabled-capability settings
  identify the offending field. Documented precedence is deterministic, and independent
  configurations in the same process do not leak values into one another.
- **W2-AC4:** Project/document/segment references round-trip. Emoji, combining marks, CRLF,
  repeated text, empty documents and boundary spans follow the specified policy. Stale hashes,
  out-of-range spans and split surrogate pairs fail explicitly; no text is silently changed.
- **W2-AC5:** The touched service rejects an unauthorized project/operation without relying
  solely on the route. Valid RG behavior and selected legacy request aliases still work.
- **W2-AC6:** New context/settings modules import without database/provider calls or private
  configuration loading. Existing offline tests remain green; new modules pass focused Ruff
  and strict type checks. Record precisely which old paths still use compatibility settings.

Each slice is a reviewable change with its own tests. Source/configuration contracts come
first; no additional generated test suite should merely duplicate those implementations.
A fake adapter proves routing/identity boundaries, not Mongo atomicity or deployment isolation.

## Scope, cleanup and rollout

Reuse existing normalization, auth and span helpers. Remove duplicated defaults/constants
only after each touched consumer uses their single owner. No new ORM, no collection/index
migration, no full import builder, no CQ/SHACL engine and no ODK integration belong here.
The selected core ontology's unresolved import details remain Workpackage4 inputs.

Keep supported consumers on their current path until the selected replacement is tested.
Backend supplies functionality/contracts; Patrick owns interface changes. Intentional
inbox/API migration remains possible without imposing an unchanged-UI requirement on WP2.
The original checkout and production configuration are preserved.

## Decisions and readiness

WP1's technical baseline and inventory are sufficient to review this structural package.
Pending real-document selection, grading rubric and domain sign-off still gate later
quality claims, not these identity/configuration changes. The optional ODK pilot is not a
prerequisite. Johannes authorized implementation after the rundown; all four slices are
implemented and verified locally. No subsequent package has been started.

The code-point/UTF-16 boundary above is implemented with regression evidence.
Shared review/publishing permissions remain a product decision before those
operations are enabled; preserve current access behavior on retained RG paths meanwhile.
Do not invent deadlines, extra project roles or approvals.

## Architecture alignment (2026-09-24)

Keep DocumentRef and project settings as the common identity. WP16/26 add generic source revision storage and real corpus access grants; a configured project ID is not a permission check.
See the [backward audit and assigned refactoring](ArchitectureAlignment.md) for current code, owners and required proof.

## Design requirements for this package

- **DRY:** keep one implementation of each rule; reuse existing routines and remove superseded code when its consumers have moved.
- **Industry-standard design:** use established library/protocol contracts, typed boundaries and explicit failure semantics; justify extra abstraction with a current consumer.
- **Full modularity:** organize modules hierarchically by concern. Keep routes thin, algorithms separate from I/O, and control flow shallow; use focused functions instead of deeply nested loops or generic orchestration frameworks.
- **Functional core:** prefer pure transformations with explicit inputs and outputs, and small I/O boundaries where applicable. Rewrite and trim to needed functionality; serve this infrastructure first, generalize through demonstrated reuse.
- **Separation of concerns comes first:** keep call paths short and persisted state minimal, with one authority for each fact. Reuse the existing frontend and UX routines; make user-visible changes deliberate and reviewable.
- **Verification:** apply the [shared completion gate](archive/ImplementationReview-2026-09-22.md#shared-completion-gate), including strict checks on new modules, focused behavioral tests, frontend compatibility where relevant, and a replacement/deletion inventory.

[Implementation map](archive/ImplementationReview-2026-09-22.md#implementation-order) · [Overall plan](refactor_plan.md)
