# WP6 accepted-example retrieval handoff

Status: preparation, 2026-09-23. This defines the seam between [WP5's accepted
result store](../Workpackage5.md), [WP4 snapshots](../Workpackage4.md),
[WP6 retrieval](../Workpackage6.md) and [WP7 ranking](../Workpackage7.md).
WP6's retrieval and index adapters are still pending. WP5 already supplies the
bounded candidate-reference and accepted-record queries in
[acceptance service](../../src/datamodel_workflow/threads/acceptance/service.py); reuse those
instead of another draft/acceptance filter.

## Eligibility before similarity

WP5 owns acceptance and returns eligible **accepted document references** for one
explicit project, branch, task, snapshot and corpus. That query excludes drafts,
rejected/unreviewed work, superseded accepted revisions and historical generated
results. The calling route/worker must establish project authorization and
intersect these references with the current permitted source-text revisions;
the historical accepted store cannot infer the latest source revision. An index
filter cannot broaden that eligible set. Exclude the input document (and any
same-source revision policy chosen for the task) before ranking.

WP6 gives those references/IDs and query text to the single Embedding ranker, then loads at
most the selected `N` accepted records in one bounded read. This keeps Mongo out
of the vector search path and avoids fetching full output for every candidate.
Index hits outside the eligible set are discarded. If an indexed ID resolves to
a changed/deleted acceptance or mismatched pinned context, omit it and record a
reason; do not substitute a draft or legacy generated item. Deterministic ties
use a stable ID. A missing vector or empty accepted set yields an empty example
list plus a visible reason, so a clean-start modelling/annotation run proceeds.
Candidate limits must report truncation or page through the eligible set; silently
ranking only an arbitrary first page can miss the nearest accepted example.

The returned example is neutral data: source/document reference, accepted
annotation or model output, exact snapshot/text identity, and optional reviewed
explanation. Prompt formatting belongs to WP8's prompt registry; WP6 owns no
annotation-specific or modelling-specific renderer. WP7 may use accepted co-usage
only after it exists and keys the derived ranking by the accepted-set revision.
The index manifest separately pins embedding model/version, preprocessing,
dimension and text hashes; a text hash alone cannot identify vectors.

## Acceptance checks at the seam

Use fixtures where a closer vector is unreviewed, from another project/branch,
from a superseded revision, or from a different snapshot; none may reach either
annotation or modelling prompts. Verify one ranker call, bounded record reads,
stable tie order, and the zero-example path. A repository fake can test the data
flow; WP5's accepted-only access and concurrent acceptance claims still require
its own Mongo integration tests. Do not use WP1 held-out evaluation examples as
retrieval candidates or treat a generated draft as an accepted example.
