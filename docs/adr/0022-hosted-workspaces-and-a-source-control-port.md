# ADR-0022: Hosted project workspaces behind a source-control port DMW owns

- Status: accepted by Johannes 2026-10-21 ([verbatim](../sources/johannes-intent-2026-10-21.md#server-keys-batching-memory-profiles-source-control-same-morning-verbatim)), including the four open points (transfer ceilings, daily backup batch, owner-only private areas, the squash mechanism); a check against industry design patterns is still to be done
- Date: 2026-10-20; revised 2026-10-21 after Q-122 to Q-125
- Deciders: Johannes
- Requirements: FR-VERSION-1 to 8, FR-CORPUS-1, C-1 to 3, NFR-4, NFR-15;
  [source-control contract SC-1 to SC-40](../requirements-source-control.md).
- Decisions: [Q-114], [Q-122], [Q-123], [Q-124], [Q-125]. Evidence:
  [2026-10-20 verbatim][J-20] and [2026-10-21 verbatim][J-21], passages
  “On ADR-0022” and “On Q-122” through “On Q-125”.
- Builds on [ADR-0003], [ADR-0015], [content D-1 to D-5][Content],
  [connector workspaces][Connector], [Threads][Threads] and [processes][Processes].
  Affects [MVP 3 M3-10, M3-11 and M3-1][Plan].

## Context and what changed on 2026-10-21

Q-114 requires frictionless automatic or on-demand updates, work saved in DMW's cloud,
and replaceable source control, potentially based on NRESE. The newer decisions refine
this direction. Johannes accepted this revised choice on 21 October; implementation and
benchmarking remain separate.

- Only material a user changes or works on needs checkout. Frozen sources stay in
  DMW's database/server and are accessed there; opening DMW must not fetch megabytes.
  The old proposal's full read-only source checkout on every PC is removed.
- DMW's Git host is primary. GitHub is occasional backup, not an upstream dependency
  or a mirror of each change. A new `HisQu/DMW-data` repository is likely, with project
  subfolders and branches per project/checkout. Creating it still needs Johannes's go-ahead.
- One project is one shared cloud workspace. Users attach several projects and have
  branches/areas within them. This replaces the old per-user-per-project workspace model.
- Users work on pre-merged states and propose merges. Changes, including source updates,
  arrive prepared in the curator's inbox. Curators inspect, comment/send back, accept
  or make small attributed fixes. Squashing must retain expandable provenance.
- The host and pre-merge run on the server. RG text may be hosted: Johannes confirms
  publication on RG Online and DHI permission. The old publication blocker is removed.

Existing contracts still matter. VersionStore supports immutable objects and atomic
multi-ref compare-and-swap; B alone owns ref policy. Change sets contain linked changes
and merge all-or-nothing. Threads bind exact versions and record frozen inputs.
The existing bounded source-input cache already fetches selected missing text units;
it should be reused, not replaced with full source clones.

There are explicit specification conflicts to reconcile on acceptance:

- ADR-0003 and content D-5 currently require a two-parent merge commit. Q-124 adds
  squashable final commits with retained history; this ADR proposes an optional squash path.
- ADR-0015/processes P-4 place item tools on connectors. Q-124/Q-125 require prepared
  server-side work without a curator PC. This proposes bounded, vetted server preparation
  jobs, not general server execution of user item tools. The converter/runtime seam needs
  a component-spec update; this document does not claim it already exists.
- FR-VERSION-8 says a merged version appears on the mirror; clarify that it appears in
  the next successful scheduled batch. The mirror is not synchronous with merge.
- M3-10/11/1 still describe optional upstream-primary sources, per-user workspaces,
  full source materialisation and a curator connector host. Their acceptance scenarios
  need updating. Q-125 also replaces Q-119's old restriction on hosted RG text.

## Proposed boundary and ownership

Module B owns logical repositories/collections (`project_content`, `corpus`, `source`,
`workspace`), version/ref policy, workspace mappings, change sets and review records.
The existing one-bare-repository-per-collection layout may remain; a cloud workspace is
a project-level record joining these collections, not a demand for one physical Git repo
or one repo per member. Shared sources retain explicit access grants.

Module A owns identities, memberships, permissions and token revocation. B receives
the actor; API/Git entry points ask A for permission, then apply B's ref policy.
Module C subscribes to durable events and owns preparation Workflows/Threads.
Module D owns RDF checks and provenance projection through contracts. The connector
owns only the PC materialisation, cache and synchronization adapter.
See [SC-25 to SC-27](../requirements-source-control.md#sc-25) and
[SC-31 to SC-35](../requirements-source-control.md#sc-31).

The ports separate backend facts from DMW decisions:

1. **VersionStore:** immutable object/tree/version reads and writes, listings, diffs,
   merge bases, parent traversal, retention roots and expected-value multi-ref transactions.
   Extend the current contract for retained history and replay; no Git handles leak out.
2. **RepositoryHost:** create/list/archive by stable ID and kind; authenticated selected
   fetch/proposal push; checkpoint/restore; mirror mapping; durable event replay. Ordinary
   Git pushes never bypass accepted-head checks or curator review, including source updates.
3. **WorkspaceSync:** list/attach/detach project workspaces; select and materialise pinned
   items; save with expected heads; discover prepared versions and conflicts. Connector
   code outside its adapter has no Git commands or backend-specific IDs to interpret.
4. **Preparation service:** C supplies pinned input heads and an idempotency key; B's
   merge service returns an isolated candidate or conflicts plus immutable result refs.
   C coordinates conversion/checks and submits the review package; it cannot approve it.

Contracts carry DMW actor/project, opaque immutable IDs, digests, expected heads,
selection, capabilities, byte budgets and operation IDs. Errors distinguish denial,
not-found, stale head, semantic conflict, unsupported capability, exhausted budget and
retryable unavailability. Timed-out mutations are queried/retried by operation ID.
The [SC contract](../requirements-source-control.md#sc-32) is the backend acceptance
surface; it is not a claim that these extensions have been implemented.

## Project workspace and selective transfer

The server stores one workspace record per project: member attachments, accepted
project refs, mounted sources pinned by collection/version, automatic/on-demand policy,
user working branches and optional user-specific areas. A user may attach several
project workspaces. Each PC keeps only selected working files and bounded caches.
Acknowledged edits live on the server and are recoverable on a newly paired PC.
Dirty/offline edits reconcile via device/user branches; never overwrite another save.
See [SC-1 to SC-4](../requirements-source-control.md#sc-1) and [SC-10](../requirements-source-control.md#sc-10).

Opening the app or attaching a workspace retrieves descriptors and refs, not bodies.
Frozen source bodies stay in the server/database at immutable versions. App/tool reads
request bounded selected units. A tool requiring files receives only its pinned inputs
through the existing source-scope/cache path, rather than a mount of the whole source.
All required inputs must be materialised before the run; no mutable lazy read mid-run.

The Git adapter should combine partial clone (omit unneeded blobs), sparse checkout
(restrict working files), shallow/selective fetch where useful, and reusable packs/caches.
Sparse checkout alone does not bound network transfer; shallow history is a client
optimization, never deletion of authoritative server history. Capability negotiation
must fail clearly if filtering is unsupported rather than silently clone everything.
These Git features are documented in [git-clone](https://git-scm.com/docs/git-clone).

Proposed measurable targets on the fictional fixture in
[SC-5 to SC-9](../requirements-source-control.md#sc-5): cold open at most 512 KiB;
unchanged warm open at most 256 KiB; both zero bodies and zero GitHub calls. First
materialisation at most selected missing body bytes + 2 MiB; incremental update at
most missing selected body bytes + 512 KiB; unchanged cached bodies are not refetched.
These count deferred work too. They are proposed budgets to benchmark, not measured results.

User-specific data is owner-only private data under the accepted policy. Until isolation is
implemented, private areas stay disabled or physically isolated (recorded 28 Oct, **built
provisionally, awaiting acceptance**). Safe design: disable private areas until enforced, or isolate them
in owner-only storage that is never included in a shared pack or GitHub mirror. A Git
branch, hidden ref or sparse path is not an access-control boundary. Exclude secrets,
runtime environments and rebuildable caches from all versioned sync.

## Preparation, collaboration and events

A source push/import commits to DMW's primary host. In the same durable publication
boundary, B records `ref_updated`: event ID, repository/ref, old/new IDs, actor/time,
per-ref sequence, transaction and origin/correlation IDs. Delivery is at least once,
ordered per ref, replayable after restart. Failed/no-op writes emit no movement.
An outbox or equivalent durable reconciliation prevents lost or phantom events.
See [SC-28 to SC-30](../requirements-source-control.md#sc-28).

C watches only the configured source refs. With `automatic` (default), a new version
starts one durable preparation operation per connection/version; with `on_demand`, it
records availability until asked. Duplicate events/retries reuse the operation. Mirror
and candidate refs do not recursively trigger the same source-update process.
The library Workflow “Update the source” remains the process boundary in M3-1; its
runner changes from waiting for a curator connector to server preparation.

Server jobs use pinned converter/merge/check versions, bounded resources and no ambient
user credentials. They prepare conversion, impact findings and isolated merge candidates
even when curators are offline. Pre-merge is not acceptance: accepted corpus/project
heads remain unchanged. A semantic conflict retains both inputs for resolution; existing
item-level conflicts remain until an accepted triple-merge rule replaces them.

Users can select a colleague's visible proposal, inspect its diff and adopt a prepared
state into their own working branch through the app. Running Threads and tools keep
their exact versions; moving workspace defaults takes effect only between turns or by
an explicit new binding. New target commits require preparation/checks again.
See [SC-11 to SC-14](../requirements-source-control.md#sc-11).

## Curator inbox and expandable squash

The inbox package contains the base, target and proposal heads, prepared result,
meaningful diff, conflicts, checks, impact findings, authors and discussion links.
Curators accept, send back with comments or scrap; small fixes create new attributed
versions and invalidate prior checks/approval where affected. Acceptance compares
the exact reviewed heads and publishes the linked change set all-or-nothing.
See [SC-15 to SC-17](../requirements-source-control.md#sc-15).

Proposed concrete squash profile, for Johannes to accept:

1. Keep constituent commits and parent edges under immutable protected archive refs.
   Keep a versioned `dmw-change-manifest/1` outside the ontology. It records original
   object/version IDs, exact parent order, replayable item deltas, author/committer/time,
   source bindings, converter/check versions and review/fix record IDs.
2. Record a separate [W3C PROV-O](https://www.w3.org/TR/prov-o/) bundle: versions are
   entities, edits/merges/reviews activities and humans/tools/services agents, linked
   by derivation, usage, generation and attribution. Its immutable manifest supplies
   patch/ordering details that PROV-O itself does not define.
3. Create a one-parent squash commit on accepted `main` with the prepared final tree.
   A `DMW-Change-Manifest` commit trailer names the immutable manifest ID/digest; that
   manifest names the provenance bundle. A durable receipt maps the final commit back
   to the manifest and review. Avoid a circular digest: the manifest does not contain
   its squash commit's eventual ID. Do not rely on mutable Git notes alone.
4. Make archive roots, manifest, bundle and review evidence durable before publishing
   the squash result. A failure must leave accepted heads unchanged. Expansion traverses
   archived commits plus the manifest, reconstructs the full DAG and reviews, and
   replays deltas from the recorded base to verify the final tree/digest. Expansion
   changes a history view/export, not the existing accepted commit or references.

This retains history while keeping the ontology and first-parent log small; squash
does not promise to remove historical storage. Non-squashed merges remain supported.
See [SC-18/19](../requirements-source-control.md#sc-18),
[SC-36 to SC-40](../requirements-source-control.md#sc-36). Every handed-out reference,
including unmerged/scrapped work and segment spans, must survive GC and migration.

## Occasional mirror and operational backup

Proposed cadence: one daily window, at most one automatic batch in 24 hours, skip if
unchanged; an administrator can request a batch. Saves, opens and ref events never
call GitHub. A single worker coalesces updates with bounded requests/bytes, retry
backoff and no GitHub Actions/CI. Initial proposed ceilings are 20 REST calls and ten
push requests per batch, retries included. Size/ref preflights and configurable headroom
are still required: a low frequency alone does not ensure low resource use. Check current
[GitHub repository limits](https://docs.github.com/en/repositories/creating-and-managing-repositories/repository-limits)
and [API limits](https://docs.github.com/en/rest/using-the-rest-api/rate-limits-for-the-rest-api)
before provisioning; do not infer Git transport limits from REST quotas.

Likely destination: one new `HisQu/DMW-data`, created only after Johannes authorizes it.
A browseable snapshot has `projects/<project-id>/...` subfolders; namespaced branches
such as `projects/<project-id>/collections/<collection-id>/checkouts/<checkout-id>`
retain selected source histories. A mapping manifest preserves original repo IDs,
refs, commit IDs, archive/provenance roots and checkpoint time. This is an aggregate
backup export, not a blind `push --mirror` from several repos. Restoring must recover
original references, not assign snapshot commit IDs as historical versions.

Export an explicit allowlist; private areas, credentials and caches never enter it.
External edits return as mapped proposals or quarantine, never direct accepted-head
updates. Disable unrelated automated GitHub jobs. DMW sync/review remains available
during a mirror outage, with the last successful checkpoint and failure visible.

The mirror is not a full DMW backup. Consistent protected operational checkpoints must
also cover database records, permissions, review/comments, workspace mappings, all
recorded-version roots and event cursors. Test restore and duplicate-event handling.
See [SC-20 to SC-24](../requirements-source-control.md#sc-20).

## Options and proposed choice

1. **Embed Forgejo/Gitea behind DMW's ports.** Provides maintained Git hosting and
   [mirror facilities](https://docs.gitea.com/usage/repository/repo-mirror/), but adds a service, identity/permission integration and a UI that
   overlaps DMW. DMW could own refs via a coordinated hosting interface; this requires
   proving atomic publication and hook/cache consistency, not writing its repositories
   behind its back. It does not itself solve selective inputs, semantic pre-merge or
   provenance. Resource and partial-fetch behaviour need measurement; no RAM claims here.
2. **Serve DMW-owned Git repositories over HTTPS; DMW owns policies and preparation.**
   Proposed preference. Keeps the accepted single DMW review/permission system and
   current VersionStore, with Git's maintained pack transport. Costs include transport
   security, quotas, maintenance/GC, backups and event recovery. Git's
   [http-backend](https://git-scm.com/docs/git-http-backend) is a candidate, not proof that
   B owns all writes: ordinary [receive-pack](https://git-scm.com/docs/git-receive-pack) changes refs. Its object quarantine alone
   is not a staging ref namespace. Use an isolated intake repository, then let B verify
   policy, import objects and atomically publish proposals. Prove this boundary before
   choosing a simpler receive path. HTTPS only initially; no SSH host proposed.
3. **DMW-native manifest/blob transport, initially Git-backed or later RDF/NRESE.**
   Can serve selected objects without Git checkout overhead. Requires its own sync,
   history and conflict/recovery behaviour and a Git export story for FR-VERSION-2.
   Use it now for frozen scoped inputs; keep it eligible for workspace sync if it meets
   the SC contract. Q-114 explicitly allows NRESE later, so lack of Git wire protocol
   is not a reason to rule that replacement out.

Option 2 remains proposed, subject to conformance and measured budgets. No option
automatically meets the whole contract. GitHub as primary conflicts with Q-122.
A future NRESE backend implements VersionStore/RepositoryHost and either Git transport
or a new WorkspaceSync adapter. It preserves legacy Git IDs as immutable aliases or
keeps a readable Git archive; equivalent RDF triples alone cannot preserve byte refs.

## Follow-up and remaining choices

On acceptance, the orchestrator must reconcile requirements FR-VERSION-2/8, architecture
§2/§4.1, content D-1/D-5 and ports, connector/protocol workspaces, processes/Threads
event triggers and server preparation, and M3-10/11/1. No implementation is added here.
The [SC assessment](../requirements-source-control.md) is the handoff to NRESE.

Four proposed decisions remain: accept/adjust transfer budgets after fixture measurement;
accept daily mirroring and the aggregate allowlisted layout; define private-area
visibility/retention; accept the squash-manifest/PROV profile and bounded server-job
exception. These are proposals, not new decisions attributed to Johannes.

[J-20]: ../sources/johannes-intent-2026-10-20.md#mvp-3-decisions-q-113-to-q-121-same-day-verbatim
[J-21]: ../sources/johannes-intent-2026-10-21.md#verbatim
[Q-114]: ../open-questions.md#q-114--how-a-new-upstream-source-version-is-detected-and-pulled
[Q-122]: ../open-questions.md#q-122--where-a-sources-primary-copy-lives
[Q-123]: ../open-questions.md#q-123--what-a-hosted-workspace-is-and-who-sees-it
[Q-124]: ../open-questions.md#q-124--whose-connector-runs-an-automatic-source-update
[Q-125]: ../open-questions.md#q-125--where-dmws-git-host-runs-for-mvp-3
[ADR-0003]: 0003-built-in-versioning-and-collaboration.md
[ADR-0015]: 0015-tools-run-on-the-hosts-connector.md
[Content]: ../components/content.md
[Connector]: ../components/connector.md
[Threads]: ../components/threads.md
[Processes]: ../components/processes.md
[Plan]: ../mvp3/build-plan.md#lane-s--sources-and-workspaces
