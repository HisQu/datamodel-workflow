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

The developer-only `scripts/verify_publication_staging.py` harness now prepares
that authenticated staging test. Its input is the strict check's **synthetic**
`tests/support/publication.py` fixture, not the RG Core closure or a domain
release decision. First write its six seed files locally:

```powershell
.venv_test/Scripts/python.exe scripts/verify_publication_staging.py --write-seed .local/wp12-publication-seed
```

Seed those exact files into a dedicated nonproduction branch under the
configured GitHub App owner, then record the resulting full branch commit SHA.
The staging branch should contain no release tag for the chosen version. The
default invocation reads the Git head, tag, and all six pinned seed blobs and
runs the real strict publication checker; it makes no Git or Mongo writes:

```powershell
.venv_test/Scripts/python.exe scripts/verify_publication_staging.py --repository HisQu/datamodel-workflow --branch staging-wp12 --expected-head YOUR_40_CHARACTER_SEED_COMMIT_SHA --version 0.0.1 --operation-id wp12-staging-1
```

After reviewing that preflight output, the same command with `--execute`,
`--mongo-uri mongodb://localhost:<port>/`, and
`--mongo-db dmw_publication_staging` calls the existing GitHub App publisher
and Mongo publication journal. It writes the owned synthetic files, generated
output and receipt in one Git commit, advances the staging ref without force,
creates `staging-wp12_v0.0.1`, records the operation and latest version, and
replays the same operation ID. It reports the commit, ref, tag, journal flags,
and replay commit and requires them to agree. Repeating the execution command
with the same operation ID can resume an operation whose commit was recorded
before the ref/tag/latest steps completed. Keep the Mongo database isolated;
the harness creates its staging branch-registry row there if absent. It uses
the existing `github_io` GitHub App environment credentials and does not print
them. Never
point this synthetic verification at a production ontology branch.

On 2026-09-25 the authenticated staging gate passed in
`HisQu/datamodel-workflow`, using new branch `staging-wp12-20260925` and the
six synthetic fixture paths only. The seed commit was
`3f236668a081604203e66586762256ef071b83eb`. Read-only preflight verified
that exact head and all six blobs; strict checker report SHA-256 was
`6637d033026fba58f965e46efcfd3a3c00a16ff219741fa3291bf8352a917db3`.
Execution with operation `wp12-staging-20260925`, isolated local database
`dmw_publication_staging_20260925`, and version `0.0.1` created commit
`4f2769556ff0a52822448fc21c473a1aa7e5678a`. The branch head and
`staging-wp12-20260925_v0.0.1` tag both pointed to that commit; the operation
journal recorded its commit and tag, and the branch registry recorded latest
version `0.0.1`. Both the immediate replay and a separate fresh-process replay
returned the same commit with no new Git commit or tag. No production ontology
branch or domain release was changed. The staging branch, tag, and local
database remain available for inspection.

Remaining release gates: resolve semantic release issues in the selected
Core closure and confirm the shape destination; complete historian review through
the implemented contract review interface of real CQ outcomes, shapes and accepted fixtures;
wire the shared checker CLI into
the ontology repository's developer PR checks and select an optional ODK build profile, if needed; and
verify viewer/generation consumption of a separate own-module version. Legacy
upload/merge publishers must remain disabled or enter this gate until those
paths are migrated. WP20 extraction release remains a separate decision.
