# WP12 publication implementation and remaining gates

2026-09-24, on `refactor/datamodel-workflow` in draft PR183. The implementation
prepares and publishes a reviewed Mode A candidate through one checked Git commit.
It is **not** an authorization to publish a production ontology. The real Core
closure is active for exploratory WP11 runs. Semantic release review, historian
acceptance, and staging GitHub verification are pending.

## HTTP and review contract

`GET /api/threads/{thread_id}/publication/readiness` exposes the authorized
current draft, exact branch head, generated CQ text/query/kind and SELECT
projection variables, accepted fixture IDs, applicable fixture question IDs,
and blockers. It does not claim that a generated answer or SHACL requirement
has been reviewed.

`POST /api/threads/{thread_id}/publication/prepare` selects current draft and
thread revision, expected Git head, an explicit shape review revision, and
independently reviewed ASK/SELECT outcomes and revisions for every generated CQ
and applicable accepted fixture. The server rebuilds the candidate from the
frozen WP11 prepared run and durable draft, checks the owner review receipt,
module ownership, import bytes, final TBox/shapes/CQ bytes, all WP10 catalogue
rules and accepted regressions. It returns the candidate and acknowledgement
hashes, exact owned TBox/shape/CQ source text for human inspection, file hashes
and named checker report. A missing reviewed oracle
is a blocker. There is no automatic adoption of model-proposed expectations.

`POST /api/threads/{thread_id}/publish` selects that saved preparation with its
acknowledgement hash, draft/head/revision, operation ID and SemVer. It
reconstructs and rechecks the same bytes. The acknowledgement binds owner,
thread, draft revision, expected head, source tree, generated outputs, checked
report and shape review. A changed draft or branch head fails before a write.

## Exact candidate and recovery

The frozen WP4 snapshot manifest remains the base closure. A separate
`candidate_tree_sha256` identifies changed owned source bytes before the final
commit exists; this avoids embedding the final commit hash in its own source
tree. The WP10 checker verifies the candidate source hash map, base import
hashes and owned paths while applying its normal catalogue, SHACL and CQ rules.
The publisher keeps imported closure bytes in the checked source tree and
receipt but only writes owned target sources, generated files and the receipt
to Git. Git's base tree preserves unrelated and imported repository files.
Generated combined RDF uses the same canonical blank-node and sorted N-Triples
serializer as Mode A; it never replaces editable modules. A network-disabled
30-second worker bounds candidate graph construction.

The GitHub adapter uses the existing installation authentication and Git
blobs/tree/commit/ref APIs. It creates one commit parented to the expected
head, advances the ref with `force=false`, and creates the existing scoped
version tag against that exact commit. The Mongo operation record binds the
request scope and candidate and stores a deterministic commit timestamp before
Git writes. A retry resumes from the recorded commit or recreates the same
commit object, checks any existing tag target, and completes branch-version
metadata without replacing a newer version. GitHub and Mongo are separate
systems; this is explicit recovery, not a cross-system transaction.

The final release manifest is read as a new immutable closure at the tagged
commit. The same strict WP10 checker then accepts final source and catalogue
bytes without precommit candidate mode. A CQ's optional `source_commit_sha`
records historical origin; the manifest artifact pin establishes which commit
contains the released catalogue, avoiding a circular CQ file hash.

The existing `scripts/check_datamodel.py` also loads the precommit candidate
source-tree hash, owned paths, exact source hashes and individual shape modules.
It reads each source path relative to the job directory, rejects traversal and
symlink escape, and compares claimed SHA-256 with local bytes. Released jobs
omit candidate-tree fields but can still supply `candidate_shape_modules` so
the strict checker compares their graph union to the combined SHACL input.
The CLI uses `run_check` unchanged and has no publish credentials or Git ref
authority.

## Verification and open gates

Linked Data follow-up: HTTP dependencies remain part of the checked candidate
identity but never become Git files, editable paths or receipt `file_hashes`.
The snapshot manifest supplies one dependency-role map and the shared checker
verifies their bytes; publication does not repeat a separate dependency validator.
The receipt records `linked_dependency_hashes` separately. The real route test
now exercises prepare/check/publish with a frozen HTTP dependency through fake Git,
including rejection of changed or missing bytes before any write.

Offline tests inject failures after commit recording, branch advancement, tag
creation, tag recording and latest-version update; retry yields the same commit
and tag. Tests also cover concurrent branch movement, conflicting tag,
stale thread revision, import tampering, source/acknowledgement changes and
newer-release recovery. A full HTTP test runs a two-source Mode A draft through
the real WP10 checker, preparation and publishing with fake Git/Mongo boundaries.
Two disposable-Mongo tests verify unique tag/operation ownership, journal replay,
same-operation concurrency and latest-version compare-and-set recovery.
An offline round-trip test checks the final tagged-manifest form with an older
CQ origin and a newly reviewed CQ that has no prior source commit.
CLI regressions compare candidate and final-release report identities and show
that an altered combined shape or escaping candidate path fails.
The current focused tests pass; no remote repository mutation or paid provider
call was made. The Git database sequence follows the official
[GitHub Git database documentation](https://docs.github.com/en/rest/guides/using-the-rest-api-to-interact-with-your-git-database)
and [non-force reference update contract](https://docs.github.com/en/rest/git/refs).

Remaining release gates: run a disposable staging GitHub repository test for
the exact authenticated API sequence; resolve semantic release issues in the selected
Core closure and confirm the shape destination; complete historian review through
the implemented contract review interface of real CQ outcomes, shapes and accepted fixtures;
wire the shared checker CLI into
the ontology repository's developer PR checks and select an optional ODK build profile, if needed; and
verify viewer/generation consumption of a separate own-module version. Legacy
upload/merge publishers must remain disabled or enter this gate until those
paths are migrated. WP20 extraction release remains a separate decision.
