# WP5 thread storage and acceptance boundary

`threads`, `thread_items`, `acceptance_operations` and `accepted_results` are
additive collections for new workflow threads. Existing annotation/ontology
collections and their uniqueness rules remain in place. This package does not
switch any legacy route or frontend consumer. WP9 must adapt the new thread
command/query boundary before rollout. Any later neutral migration belongs to
WP23 if an active consumer needs it; pre-refactor ontology history is not a prerequisite.

Daniel's accepted six-module Core commit is the starting snapshot baseline for
new threads. The minimum human-review flow has one owner editing and accepting
their own thread. D4's separate opt-in path may auto-accept validated batch
results. Revision checks protect retries and two tabs from that same owner;
they do not establish shared editing, assignment or multiple approvals. New
refactor-era snapshots and audit remain durable; the original checkout and its
data are preserved.

An attempt pins its exact `DocumentRef` text revisions, the existing WP4
`DatamodelSnapshotRef.closure_sha256`, prompt revision, effective intent message
item IDs, and CQ/shape artifact revisions. Drafts remain thread items. A new
attempt resets the draft revision; an old attempt cannot write a new current
draft. The initial user message and follow-ups are append-only items.

Standalone MongoDB at `127.0.0.1:27027` does not provide a transaction across
these collections. Acceptance therefore uses a persisted operation and one
atomic accepted slot per project, branch, task, snapshot closure, document and
exact text revision. The slot contains the complete content, annotation and
ontology links, provenance and revision. An operation first claims a still
reviewable thread/draft with a CAS update. It then writes a pending slot using
the expected prior accepted revision. The previous accepted record remains
visible in the same slot until the accepted audit item is durable. The complete
new slot is then published before the thread changes to `accepted`. Recovery
clears pending and completes the operation. While pending,
another replacement cannot write the slot. Repeating the same operation ID and
draft revision returns the same result; reusing an ID with changed command data
fails. A stale competing accept returns the current revision and a top-level
content-key diff without another owner's accepted payload. The finalizing
operation state preserves a receipt if the slot is replaced after its pending
flag clears but before the operation is marked complete. Recovery checks the
slot's revision, scope and operation provenance before entering that state.

The thread's pending item reservation and sequence increment are one atomic
document update. The item insert is replayable by item ID. This covers crashes
between thread state changes and append-only audit writes without claiming
multi-document atomicity. Recovery requires the original owner and project.
Stored item keys include the thread ID; two threads may use the same external
item ID. Reusing an item ID within one thread is rejected before reserving a
new sequence or changing the thread.
`recover_pending` replays only that scope's prepared/finalizing operations. It
finishes persistence of an already requested acceptance, never a provider call
or a paid generation rerun. A cancelled or
edited draft before the claim cannot be accepted; after the claim it cannot
be changed until acceptance finishes. A late run completion cannot resurrect a
cancelled thread.

Thread creation can replay the initial item after a crash between its insert
and item insert. Item reads and recovery use bounded pages/batches; a temporary
adapter for an explicitly retained current frontend consumer reads at most two
legacy candidates and requires explicit identity if more than one is eligible.

`eligible_document_refs` projects only exact accepted `DocumentRef`s under
project, branch, task, snapshot and corpus filters. A caller must intersect
them with its currently authorized source revisions before vector ranking.
`accepted_only` loads a selected exact scope after ranking. Pending first
acceptances are excluded; pending replacements show the prior complete record.
The collection contains only new workflow acceptances, so historical generated
outputs are not candidates. User-authored legacy CQ text remains untouched in
its existing store.

These are internal repository methods. They validate scope consistency but do
not authenticate project membership; the future route/worker adapter must pass
an already authorized project scope. The eligible-ID query raises when its
candidate cap is exceeded, so retrieval cannot silently rank only a prefix.

Focused tests use a unique `dmw_wp5_disposable_*` database on loopback port
27027 and drop only that generated database. They inject a failure after each
acceptance persistence step, replay, and test competing accepts, identity
isolation, cancellation/edit races, audit uniqueness and replacement visibility.
