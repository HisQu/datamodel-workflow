# Source-control requirements

Status: proposed 2026-10-21 by lane h6; Johannes found its open points acceptable the same
day, with [ADR-0022](adr/0022-hosted-workspaces-and-a-source-control-port.md) ("I find all
of those acceptable", [his words](sources/johannes-intent-2026-10-21.md#server-keys-batching-memory-profiles-source-control-same-morning-verbatim)).
Recorded as accepted on 28 Oct, **built provisionally, awaiting his confirmation**.
Implements the direction of Q-114 and Q-122 to Q-125; it does not change the accepted
[requirements](requirements.md) and [ADR-0003]. The numeric budgets are budgets to
benchmark, not measured results; benchmarks and implementation conformance remain to be
demonstrated.

This is an acceptance contract for Git and a future RDF/NRESE implementation.
Every SC-ID is stable. “Must” describes required observable behaviour if accepted;
an implementation may exceed it. Git is the initial adapter, not the domain model.
An assessment must report pass, fail or not demonstrated for each ID, with evidence,
adapter/version, fixture digest and any improvement proposed. No implementation
compliance or performance result is claimed here.

Decision evidence: [2026-10-21 verbatim][J-21], passages “On ADR-0022” and
“On Q-122” through “On Q-125”; [Q-114 verbatim][J-20]. Links below point to the
corresponding decided status lines. Existing contracts: [content D-1 to D-5][Content],
[Threads T-3, T-4 and T-14][Threads], [processes P-15 and frozen source scopes][Processes].

## Repositories and kinds

### SC-1
**Repository identity and lifecycle.** Must create, list and archive logical
repositories of kinds `project_content`, `corpus`, `source` and `workspace`, with
stable ID, owning project or sharing grant, and policy. Test two projects and a shared
source: names may change, IDs and old reads must not; archived repositories refuse writes.
Rationale: explicit ownership supports hosting and replacement ([Q-114], [Q-123]).

### SC-2
**One project workspace.** Must expose exactly one cloud workspace per project,
shared by its members, with user branches/areas and device branches as needed. A user
may attach several projects. Test two users on one project and one on two projects:
both see the same project workspace ID; their attachments and work remain distinguishable.
Rationale: a workspace is a project collaboration space ([Q-123]).

### SC-3
**Durable work, separate runtime state.** Must save acknowledged workspace edits and
their author on DMW's server. A freshly paired PC must recover them and the mounted
version descriptors. Secrets, tool environments and rebuildable caches must be excluded
from sync and mirrors; test with fictional secret markers and cache files.
Rationale: cloud continuity without copying PC runtime state ([Q-114], [Q-123], [Connector]).

### SC-4
**DMW primary, local operation.** Must serve normal saves, review, sync and historical
reads without GitHub. Test with all GitHub traffic blocked and, separately, a local DMW
stack. The initial Git adapter must export history readable by standard Git tools.
Rationale: DMW owns the primary; built-in local versioning remains required ([Q-122], [ADR-0003]).

## Checkout and transfer efficiency

### SC-5
**Frozen material stays on the server.** Must keep authoritative frozen source bodies
in DMW's server/database and permit bounded reads at pinned versions. Opening or attaching
a workspace must fetch zero source body bytes. Test with a large mounted source and no
requested input. Explicit tool reads may fetch selected units; they are not a source checkout.
Rationale: opening DMW must not download megabytes of frozen data ([J-21], “On ADR-0022”).

### SC-6
**Only selected work is materialised.** Must accept an explicit item/path selection,
pin it, and materialise only it and declared dependencies. Test one edited module in
a large project: unrelated bodies and history blobs are absent. Changing the selection
must be explicit; unsupported filtering must fail clearly rather than clone everything.
Rationale: check out only what the user works on ([J-21], “On ADR-0022”).

### SC-7
**Open budgets.** On fixture F below, a cold open/attachment must receive at most
512 KiB of source-control metadata and zero bodies; an unchanged warm reopen at most
256 KiB and zero bodies. Neither may call GitHub. Count discovery and background sync
caused by open, not just the first HTTP response. Measure browser and connector together.
Rationale: measurable protection against repeated downloads ([J-21], “On ADR-0022”);
the numbers are proposed, not Johannes's agreed thresholds.

### SC-8
**Incremental transfer and cache reuse.** On F, first materialisation must receive at
most S + 2 MiB, and an update at most M + 512 KiB; S and M are defined below. Repeating
an unchanged selection must fetch zero bodies, including after reconnect. Verify hashes
before use. Partial clone, sparse checkout, shallow fetch and reusable packs are Git
strategies, not substitutes for measuring bytes. Rationale: use Git's strengths and
improve on them where possible ([J-21], “On ADR-0022”; [Processes] P-15).

### SC-9
**Bounded transfers and jobs.** Must enforce configured pack, body, page, cache,
concurrency and server-job limits. Test an oversized object, cancelled fetch, disk-full
cache and interrupted job: no published partial version, unbounded retry or automatic
full clone. Report peak memory, disk, transfer bytes and elapsed time on F.
Rationale: efficiency includes hosted preparation and recovery ([Q-125], [Q-114]).

## Collaboration and pre-merge

### SC-10
**Concurrent and offline edits survive.** Must preserve divergent device/user work as
separate versions and offer reconciliation through source control. Test two offline PCs
editing the same base, then reconnecting: neither save overwrites the other; a conflict
or prepared merge is visible. Only server-acknowledged saves are promised on another PC.
Rationale: shared workspaces and cross-PC continuity ([Q-123], [Q-114]).

### SC-11
**Server pre-merge.** Must prepare an isolated candidate from exact base, target,
source and user heads on the hosted server, without moving accepted heads. Test with all
PCs offline; record inputs, merge algorithm version, checks and result/conflicts. A moved
target invalidates acceptance until re-prepared and rechecked.
Rationale: users work on pre-merged states; the server can prepare them ([Q-124], [Q-125]).

### SC-12
**Meaningful conflicts.** Must report conflicting items and retain both inputs, with
RDF changes shown as triples/axioms. Test reformatting alone: no semantic changes shown.
Disjoint items may pre-merge; competing changes to one RDF item must stay conflicted
unless an accepted semantic merge rule resolves them. Never silently line-merge Turtle.
Rationale: collaboration must preserve meaning ([Q-123], [ADR-0003]; [Content] D-5, D-12).

### SC-13
**Easy adoption, pinned execution.** Must let a user select a colleague's visible
proposal, preview its diff/conflicts and adopt it into their working branch through the
app, without shell Git commands or copying files. Test adoption between two users:
the accepted project version and an already-running Thread's pinned inputs do not move.
Rationale: easy collaboration with reproducible work ([Q-123], [Threads] T-3/T-4).

### SC-14
**Prepared source updates.** A tracked source movement must prepare conversion,
impact/check results and a proposal on the server, without requiring a curator's PC.
Test with curators offline: the inbox becomes reviewable; no corpus/model accepted
head changes. Preparation failures expose status and retry without a second proposal.
Rationale: curators inspect and merge prepared work ([Q-124], [Q-125]). This proposes a
limited server preparation exception to ADR-0015, not arbitrary item-tool execution.

## Review, squash and provenance

### SC-15
**Curator inbox package.** Every submitted change, source updates included, must
provide exact base/target/candidate refs, author, meaningful diff, conflicts, checks,
impact findings and discussion links. Test opening the inbox on a second PC: inspection
needs no local checkout, manual converter or independent fetch from an external host.
Rationale: final inspection should be the curator's work ([Q-124]).

### SC-16
**Review outcomes and small fixes.** Must support accept, send back with comments,
and scrap, recording reviewer, time, reason and exact reviewed head. A curator's small
fix must create a new attributed version, rerun affected checks and require a decision
on that head; test that an earlier approval cannot silently cover it.
Rationale: PR-like review with provenance for everyone's changes ([Q-124], [ADR-0003]).

### SC-17
**Atomic acceptance.** Must publish every linked item of the reviewed change set or
none, conditional on expected target and reviewed proposal heads plus valid checks.
Race acceptance with a new edit and with another merge: exactly one compatible update
wins; stale operations fail without losing proposals or exposing half a change set.
Rationale: review remains all-or-nothing ([Q-124]; [Content] D-5, FR-VERSION-4).

### SC-18
**Squash with retained evidence.** Must support one final squash commit/version while
retaining every constituent commit/version, parent edge, exact item delta, author,
committer, time, source binding, check and review/fix record. Link the final version to
an immutable change manifest and a separate W3C PROV-O bundle; retain them outside the
domain ontology. Test a two-author proposal plus curator fix: no attribution disappears.
Rationale: concise final history without lost provenance ([Q-124]).

### SC-19
**Expand and verify.** Must export the manifest/bundle and reconstruct the complete
recorded change DAG with its deltas, identities and reviews. Replay from its recorded
base must yield the final version's exact bytes/digest; test after squash, archival,
GC and restore. PROV-O alone is not a patch format: the manifest supplies replay data.
Rationale: squash must be functionally reversible as a history view ([Q-124]). Expansion
must not rewrite accepted history or change existing version references.

## Mirrors and backup

### SC-20
**Occasional backup mirror.** Must coalesce changes into scheduled, administrator-
triggered mirror batches, never mirror on each save/ref event. Proposed default: one
daily window, no more than one automatic batch per 24 hours, skipping unchanged state.
Test 100 saves: one scheduled batch, zero GitHub calls from the saves or workspace opens.
Rationale: GitHub is occasional backup, not the primary ([Q-122]).

### SC-21
**GitHub resource budget.** Must use one serial mirror worker, bounded transfer and
request budgets, backoff on limits, and no Actions/CI for mirror pushes. Proposed:
at most 20 REST calls and 10 push requests per batch, retries included; preflight size
and ref-count limits with headroom. Exhaustion pauses and alerts rather than loops.
Test an oversized batch and simulated throttling. Rationale: stay far below GitHub's
compute/rate limits ([Q-122]); budgets are proposals, not a guarantee about GitHub.

### SC-22
**Mapped backup layout.** Must support an allowlisted aggregate mirror such as
`HisQu/DMW-data`, with project subfolders in a browseable snapshot and namespaced
branches per project/checkout. Record a manifest mapping original repositories, refs
and object IDs to the backup. Test two repositories with identically named branches:
restore their selected histories and provenance without collisions or changed refs.
Rationale: one backup repository is likely; topology must remain recoverable ([Q-122]).

### SC-23
**Mirror writes are proposals.** Must import external changes into isolated proposals
with original actor/source evidence; never replace accepted DMW heads. Test a mirror
edit, including one to its snapshot branch: it is mapped to a project or quarantined
for clarification, reviewed once and not echoed through an infinite mirror loop.
Rationale: preserve external collaboration rules ([ADR-0003], FR-VERSION-8) under [Q-122].

### SC-24
**Complete operational backup.** Must back up objects, protected refs, recorded-reference
roots, workspace/collection mappings, permissions, review records, provenance and event
cursors as a consistent checkpoint. The public/allowlisted GitHub mirror is not this
backup. Restore a checkpoint in isolation: every recorded ref resolves, permissions
hold, and resumed events do not duplicate completed preparation.
Rationale: the cloud holds user work and GitHub is only a mirror ([Q-114], [Q-122], [Q-123]).

## Identity and permissions

### SC-25
**One identity and authorization authority.** Must authenticate fetch, push, API reads
and jobs as DMW actors, ask module A for access and enforce module B's ref policy. Test
invalid/revoked tokens and forbidden refs: no object/pack bytes or writes. Direct Git
clients must not bypass review, including for source updates proposed to accepted heads.
Rationale: one DMW permission/review model ([ADR-0003], [Q-124]).

### SC-26
**User-specific data isolation.** Must label user-specific areas and enforce their
read/write grants separately from shared project work, including object-by-ID fetch,
history and mirrors. Git branches, sparse checkout and hidden refs are not ACLs. Test
another member guessing a private blob ID: denied. Until visibility policy is accepted,
private areas remain disabled or physically isolated and owner-only, never mirror-exported.
Rationale: shared workspaces can also contain user-specific data ([Q-123]).

### SC-27
**Recorded actors and revocation.** Must distinguish human author, agent/tool executor,
service actor and reviewer. Git author text alone must not establish DMW identity.
Test forged commit author metadata and removal of a project member: attribution remains
auditable and all subsequent remote access is denied, including background sync/jobs.
Rationale: know who changed what ([Q-124]); DMW owns permissions ([ADR-0003]). Already
downloaded data cannot be recalled; identity deletion must not erase historical authorship.

## Events

### SC-28
**Ref event envelope.** Every durable ref movement must yield `ref_updated` with
stable event ID, repository ID, ref, old/new immutable IDs (null for create/delete),
actor, timestamp, per-ref sequence, transaction ID and origin/correlation ID. Test API,
Git push, accepted merge and restore/import paths; rejected or no-op writes emit no move.
Rationale: ref changes drive automatic updates ([Q-114], [Q-124]).

### SC-29
**Durable delivery.** Must deliver committed events at least once, in order per ref,
with replay cursors. Inject crashes before/after commit and delivery: no lost movement,
phantom event or processing against a half-published multi-ref transaction. Consumers
must deduplicate by event/operation ID and detect gaps; no global order is assumed.
Rationale: automatic updates must not rely on manual recovery ([Q-114], [Q-124]).

### SC-30
**Process trigger, not tool invocation.** Module C must map a tracked source event to
one durable preparation request per connection/new source version, using a pinned
Workflow/converter and recorded old/new refs. Test duplicate delivery and restart:
one proposal. `automatic` is default; `on_demand` records availability until requested.
Mirror-origin events must not retrigger outbound mirroring or source preparation loops.
Rationale: automatic/on-demand updates ([Q-114]); prepared inbox ([Q-124], [Q-125]).

## Swappability and the port contract

### SC-31
**Ownership boundary.** Module B must own version/ref policy, workspace mappings and
review records; A owns identity/permissions; C owns event-triggered processes; D owns
RDF/provenance projection; the connector owns local materialisation. Backend adapters
must not decide approvals or invoke Workflows. Verify by dependency/contract inspection.
Rationale: explicit, swappable ownership ([Q-114]; [Content], [Threads], [Processes]).

### SC-32
**VersionStore contract.** Must support immutable byte/object/tree/version writes and
reads, paginated listings, diff, merge-base and parent/first-parent traversal, retention
roots and atomic multi-ref expected-value updates. Reuse unchanged bodies across versions;
test a one-item edit without duplicating all other item bodies (FR-VERSION-2). Return
immutable IDs and typed conflicts, not backend handles. Run the same race, merge,
squash, replay and old-read tests on Git and NRESE adapters. Rationale: replace storage without losing semantics
([Q-114]; [Content] required ports and D-5).

### SC-33
**RepositoryHost and WorkspaceSync contracts.** Must cover lifecycle/kinds, authorized
selected fetch and proposal push, checkpoint/restore, mirror mapping, event replay,
workspace attach/list/detach, selection, save and pre-merge status. Requests include
actor/project, immutable refs, selection and expected heads; responses include verified
refs/digests, byte counts and operation IDs. Test without exposing Git paths to C or D.
Rationale: hosted cross-PC work with replaceable transport ([Q-114], [Q-123], [Q-125]).

### SC-34
**Portable failures and capabilities.** Must version the port schema and advertise
filtering, history and merge capabilities. Define permission denied, not found,
version conflict, merge conflict, unsupported capability, budget exceeded and retryable
unavailability; mutations accept idempotency keys and queries for operation status.
Test timeout/retry and an unsupported feature: no duplicate save or silent full fetch.
Rationale: replacement must be observable and recoverable ([Q-114]).

### SC-35
**Replacement assessment.** A non-Git backend must run the SC suite and document its
transport adapter, export and migration plan. Git wire compatibility is optional if
only WorkspaceSync's adapter changes; application/review logic must remain unchanged.
Test migration with open proposals, private areas, historical refs and event cursors,
then rollback. Explain any Git-history export gap against FR-VERSION-2 for acceptance.
Rationale: NRESE may replace Git without inheriting its limitations ([Q-114]).

## Data stability of every recorded version reference

### SC-36
**Exact historical reads.** Every recorded `VersionRef`, `CollectionVersionRef` and
`SegmentRef`, including proposals, scrapped work, runs, reviews, pre-merges and exports,
must keep resolving to the same bytes, collection tree and segment spans. Test rename,
new import, squash, account removal and migration; item A with item B's blob must fail.
Rationale: reproducibility survives collaboration ([Q-124]; [Content] D-2/invariants 1, 4).

### SC-37
**Retention independent of branches.** Must pin all handed-out version references
before acknowledgment. Deleting a branch, detaching a workspace, archiving a project,
shallow client fetch and GC must not remove their objects. Test unmerged/scrapped
versions and old source bodies after GC and restore, not just accepted heads.
Rationale: historical facts must survive source-control housekeeping ([Q-114]; [Content] D-2/D-5).

### SC-38
**Lossless format and ID migration.** Must preserve original bytes, serialization
versions, segmentation and version-ID aliases on replacement. An RDF store returning
equivalent triples with different bytes does not pass. Test old Git blob/commit IDs
after NRESE import; retain immutable Git archives if lossless import is unavailable.
Rationale: a backend swap cannot invalidate recorded evidence ([Q-114]; [Content] D-2/D-4).

### SC-39
**Publish only durable references.** Must make objects, location mappings, retention
roots and provenance replay evidence durable before returning success or exposing a
new head. Inject crashes at each boundary: a returned reference never becomes dangling;
unpublished objects may be collected, but retries must reconcile by operation ID.
Rationale: saved cloud work and accepted changes must be trustworthy ([Q-114], [Q-124]).

### SC-40
**Immutable evidence links.** Final versions must name change manifests/bundles by
immutable ID and digest, with a stable mapping back from the squash result. Later
discussion adds records, never mutates earlier evidence. Test tampering, missing bundle
and changed patch: verification fails explicitly; it must not fabricate a full graph.
Rationale: expansion remains verifiable across backends and backups ([Q-124], [Q-114]).

## Common measurement fixture F (proposed)

Use fictional, deterministic data: two projects, two users, two PCs; 100,000 frozen
source items totalling 1 GiB; 10,000 versions; 10,000 editable project items; select ten
editable items totalling 1 MiB. Publish the generator version, seed and fixture digest
with results. No benchmark dataset is created or claimed by this docs-only change.

S is selected current serialized body bytes plus declared dependency bodies missing
from the cold cache. After first materialisation, change one selected item (4 KiB) and
one unselected source item. M is the serialized size of missing selected/dependency
bodies at the new version, not the whole repository or historical chain. Protocol/tree/
manifest overhead is included in the allowance; unrequested body bytes are forbidden.

Measure received application bytes after TLS decryption, before transport decompression,
across every source-control response/pack, until all open-triggered work is idle.
Record cache state, filters, selected refs, raw body sizes, calls and compressed pack
sizes. Exclude static app assets, login and unrelated Thread traffic; include workspace
descriptors, ref advertisements, polling and deferred/background fetch. Repeat cold,
warm, reconnect and second-PC cases; report maxima and p95 latency over 30 runs.
Time/memory results inform later budgets; they are not invented acceptance numbers.

## Out of scope and pending decisions

This does not create a GitHub repository, deploy a host, select a product definitively,
implement NRESE, grant general server item-tool execution or change accepted merge roles.
It does not require a complete offline corpus or store Threads/secrets in versioned Git.
Reference stability does not grant access after permission revocation. Destructive
erasure conflicting with historical retention needs a separate explicit decision.

Johannes accepted the transfer ceilings, daily backup batch, owner-only private areas and
provenance/squash profile on 21 October (ADR-0022). Benchmarking and implementation
conformance remain to be demonstrated.

[J-21]: sources/johannes-intent-2026-10-21.md#verbatim
[J-20]: sources/johannes-intent-2026-10-20.md#mvp-3-decisions-q-113-to-q-121-same-day-verbatim
[Q-114]: open-questions.md#q-114--how-a-new-upstream-source-version-is-detected-and-pulled
[Q-122]: open-questions.md#q-122--where-a-sources-primary-copy-lives
[Q-123]: open-questions.md#q-123--what-a-hosted-workspace-is-and-who-sees-it
[Q-124]: open-questions.md#q-124--whose-connector-runs-an-automatic-source-update
[Q-125]: open-questions.md#q-125--where-dmws-git-host-runs-for-mvp-3
[ADR-0003]: adr/0003-built-in-versioning-and-collaboration.md
[Content]: components/content.md
[Threads]: components/threads.md
[Processes]: components/processes.md
[Connector]: components/connector.md
