# RG_data conversion proposal, 20 October 2026

Johannes: review the local branch `fix/json-from-unified-xml` in
`components/RG_data`. Nothing was pushed and no PR was opened. Generated corpus
files remain local, outside the code commits. `legacy/` was only read.

## Evidence and failures at 335bd2dc

References below name files in `components/RG_data` at the original revision,
unless a patched file is explicitly named.

- `scripts/rg_XML_to_json.py:74` searches `.//lemma`, then `reg/head/sublemma`
  (lines 76–105). The new volumes use `rg/petentenvita/head/regest`, so all ten
  produce `{}`. Lines 141–149 write that result as success. Lines 151–163 only
  call the RG 10 fallback on an exception; empty output does not raise one.
- `scripts/rg_XML_to_json.py:26–30` deletes uncertainty marks and brackets.
  The new conversion retains them. Tags alone are removed, retaining their prose.
- `scripts/rg10_xml_to_json.py:151–164,181–185,269–276` expects `eintrag/num`
  and splits at `ein_2`. Unified files contain neither. Its header pass also
  excludes name tags; its subentry-entity indexing is shifted. These obsolete
  paths are retained for historical formats, bypassed for unified volumes.
- `src/rgdata/read_rg_xml.py:98–99,108–132` selects only `eintrag` and `lemma`:
  the CLI returns zero rows. `src/rgdata/cli.py:17–18` exposes TSV exporters only.
- `run_converters.bat:4,6,8` calls the old converter, expands abbreviations in
  place, then produces ANTLR JSON. `scripts/resolving_abbreviations_json.py:54–60`
  rewrites the same volume files. This would invalidate generated JSON hashes.
  `scripts/json_to_ANTLR_parseable.py:63–65` accepts every JSON file, which would
  also consume the new manifest/collision sidecars. The patch separates derived
  abbreviation JSON and restricts ANTLR input to volume files.
- No conversion path reads `List_of_errors_RG.json` (`rg` inspection of scripts
  and src). At source lines 122 and 133 its embedded XML attribute quotes are
  unescaped; line 152 has a trailing comma and prose follows the array. It is
  documentation, not an executable correction pipeline.

The XML README describes direct head/regest children; the tag workbook records
72,698 heads and 93,031 **regest elements**. Inspection finds 104 start/end
milestone pairs (100 in RG 1; 4 in RG 8). Their prose spans sibling XML text and
inline elements rather than the empty marker elements. Treating every direct
`regest` as a complete part loses that text. The earlier v2 fallback and draft
patch both did this. This review supersedes their counts/text comparisons where
milestones or known-error corrections matter. Index containers remain excluded.

Two XML IDs have different texts twice: **10600077** and **10700081**. Keep the
first occurrence in volume JSON and preserve both records in local
`rg_json/collisions.json`; the manifest reports the collisions. Do not silently
rename them. The GS export's missing `10600677` and `10700681` suggest ID mistakes,
but only upstream can confirm them. The local baseline has 72,696 unique IDs,
not all 72,698 XML occurrences. This is an explicitly documented unresolved loss
of identity, with the omitted texts retained for review.

## Proposed implementation

One `rgdata export json` implementation is called by the existing script. A small
shared `unified.py` reader supports normal and milestone regests, keeps source
order and inline punctuation, and rejects unmatched milestone boundaries. The
CLI's TSV readers also reuse it. JSON correction rules are separate from parsing.
The old draft's unified-schema recognition is folded in; its JSON Lines command
is replaced by the requested per-volume `rg_json` objects. JSON subentry keys are
positional, retaining every logical part even where XML IDs are missing/overlap IDs.
No segmentation is inferred from dashes. Strict parsing refuses damaged XML.

`manifest.json` keeps the XML source revision, patched code revision, all ten
XML/JSON SHA-256 digests, error-list digest, applied correction IDs and collision
sidecar digest. The text-free snapshot is
[rgdata-baseline-manifest-2026-10-20.json](records/rgdata-baseline-manifest-2026-10-20.json).

`setup_env.bat` now installs the local package. `run_converters.bat` leaves the
manifested plain JSON intact and writes abbreviation derivatives to
`rg_json_resolved/`. ANTLR ignores metadata sidecars. Historical parser behavior
is otherwise unchanged. Regeneration used the patched XML-to-JSON script; the
fictional integration test exercises the two derivative scripts separately.

## Known-error disposition

**Before this patch:** neither script nor CLI applies any listed correction.
The revised XML itself already fixes the name spacing at `10800083` and the head
boundary at `10300379`. That is source editing, not converter correction.

| Listed IDs / problem | Result in regenerated JSON |
|---|---|
| 10300408 | Apply the specified name correction, scoped to that ID. |
| 10400191, 10400895, 10403859 | Apply the specified replacement-character corrections. |
| 10400830 | Replace the remaining underscore form; another correct occurrence was already present. |
| 10407235, first row | Apply the explicit numeric correction using the complete current phrase, avoiding duplication of the prefix omitted by the listed original. |
| 10407235, second row | Never insert the editorial placeholder. The preceding explicit correction removes the overlapping defective phrase. |
| 10410476 | The old quoted context no longer matches. Replace its two `10_000` tokens independently; preserve the intervening current prose. |
| 10800101, 10800391, 10801581, 10801643 | Apply the four specified spacing fixes. |
| 10100280, 10903786 | Move excess head prose to the first regest at the exact listed head prefix; retain all current text. |
| 10300379 | Head boundary already fixed upstream; preserve its revised regest rather than substituting the stale transcription. |
| 10302293 | Unresolved: the proposed corrected head names the person from 10300379. Preserve current XML; no wrong-person substitution. |
| 10904432 | Move the notice at the explicit relative clause; retain current parenthetical variants. Do not duplicate the head as the old suggestion would. |
| 10800083 | Name spacing already fixed in XML; no conversion edit. |
| 10800309, 10800368 | Recover milestone prose and add the listed head colons. Do not replace their regests with the list's empty strings. |
| 10802757 | Unresolved: XML now has a proper head and regest. The suggested truncated head and empty regest would discard current text. Preserve XML. |
| RG 8 systematic name spacing | Apply the specified joined-name separation wherever it occurs in RG 8. |
| RG 10 issue 11 note | No executable correction is specified. Unified head/regest export fixes the obsolete parser's name omission/splitting; further issue-specific edits need a concrete reviewed rule. |

35 unique entries receive a recorded correction. Four listed replacement
characters disappear. One unlisted replacement character remains in `10101671`;
v2 reports it instead of guessing. The four unsafe/stale editorial suggestions
above remain visible for Johannes rather than becoming data.

## Comparison with historical JSON

Old: `legacy/corpus/RG_data/rg_json` at `19056a1` (read-only). New: patched
`components/RG_data/rg_json`. Counts are unique IDs. Changed text is exact head
plus newline-separated source parts, as DMW composes it; “flat” collapses all
whitespace. Head changes compare exact header text. Structure changes compare
ordered subentry keys. Head-only means no subentry members, including empty ones.
Detailed added/removed/changed ID lists are local in
`v2/.local/rg-baseline/diff.json`; no corpus text is committed with this proposal.

| RG | Old IDs | New IDs | Added | Removed | Text changed | Flat changed | Heads changed | Old parts | New parts | Structure changed | Head-only old / new | Known-error outcome |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 1 | 3845 | 3845 | 0 | 0 | 3004 | 936 | 2820 | 5589 | 3973 | 836 | 0 / 0 | 1 applied; unlisted replacement character flagged |
| 2 | 10076 | 10076 | 0 | 0 | 3466 | 2443 | 128 | 15594 | 10232 | 2279 | 15 / 0 | No listed fixes |
| 3 | 2298 | 2298 | 0 | 0 | 792 | 555 | 28 | 3516 | 2371 | 517 | 8 / 0 | 1 applied; one upstream fix; wrong-person suggestion unresolved |
| 4 | 15046 | 15046 | 0 | 0 | 14257 | 7486 | 12831 | 42001 | 15084 | 6510 | 20 / 0 | 6 entries fixed; editorial placeholder not inserted |
| 5 | 9570 | 9570 | 0 | 0 | 8290 | 4737 | 7343 | 22053 | 9688 | 3388 | 21 / 0 | No listed fixes |
| 6 | 6012 | 6013 | 1 | 0 | 5522 | 2325 | 4537 | 12707 | 6023 | 2035 | 3 / 0 | No listed fixes; ID collision retained in sidecar |
| 7 | 2938 | 2938 | 0 | 0 | 2858 | 1097 | 2601 | 5579 | 2943 | 987 | 9 / 0 | No listed fixes; ID collision retained in sidecar |
| 8 | 5984 | 5984 | 0 | 0 | 5132 | 5132 | 4286 | 13386 | 5986 | 2196 | 10 / 0 | 25 applied; one upstream fix; stale truncation unresolved |
| 9 | 6307 | 6307 | 0 | 0 | 3998 | 3808 | 900 | 13538 | 6307 | 2291 | 5 / 0 | 2 head boundaries fixed |
| 10 | 9994 | 10619 | 625 | 0 | 9994 | 9994 | 9994 | 18647 | 30318 | 9868 | 5610 / 0 | Unified schema fixes; issue 11 has no executable rule |

Totals: **72,070 → 72,696 IDs; 626 added; 0 removed; 57,313 exact text changes**.
Subentries: **152,610 → 92,925** logical source parts; 92,924 are nonempty.
The 104 milestone pairs replace 208 empty marker elements, explaining the
104-part reduction from the earlier fallback's 93,029 retained element count.
No document is missing a head; one logical subentry remains empty. All 568 RG 2
appendix IDs remain separate and unchanged as keys. RG 10 has no head-only entries.

Added IDs are exactly `10600034` and `11010000` through `11010624` (625 IDs).
There are no removed IDs in any volume. Most part-count reduction is the upstream
XML consolidation; RG 10 restores names and parts absent from old JSON. The
known-error table above was checked against regenerated text, separately from
this historical comparison.

## DMW reuse and local baseline

**Load status:** complete and verified; the stack is stopped and its data is retained.

v2 `tools/rg` 1.2.0 consumes RG_data's JSON, validates XML/JSON generation digests
before reusing cached conversions, and embeds the upstream manifest in its own
manifest. Its duplicate XML implementation is removed (NFR-17). Historical JSON
clones remain readable. The seed default stays historical until the campaign
replaces the old modelling recording; the baseline explicitly sets
`RG_DATA_DIRECTORY` to the patched component clone.

Johannes approved a generic `--without-saved-runs` seed option. It omits recorded
Threads explicitly without parsing or rewriting their recordings, and retains
corpus/items. The preparation recipe can still read their corpus-key list when
building a deterministic sample.
The in-app campaign will record new runs on the new source and replace the old
10600302 recording. Instructions, storage paths and timing are in
[Local RG baseline](../demo/rg/README.md#local-rg-baseline).

## Review and PR preparation

The local branch is based on `335bd2dcead037e54e0636458c79221afe72f275`.
Code commits: `52fa050ffc09a28a567af3e5591ed86d7f06ad5c` (exporter) and
`1147168aeac1d1201779a249fa6e856fbaa6e28c` (batch derivatives).
Proposed upstream on 2026-10-20 as [HisQu/RG_data#31](https://github.com/HisQu/RG_data/pull/31),
reviewer Maximilian Berens, as `b6d9a06` and `b5b325e`: the same trees with cleaned
commit messages. The baseline manifest's `1147168` has the same tree as `b5b325e`.
Final code diff: 13 files, 430 insertions, 21 deletions. Generated `rg_json/`
changes and collision prose are deliberately excluded from all code commits.

Review locally from the component clone:

```powershell
git log --oneline main..fix/json-from-unified-xml
git diff main...fix/json-from-unified-xml --stat
git diff main...fix/json-from-unified-xml
uv run --no-sync pytest
uv run --no-sync python scripts/rg_XML_to_json.py rg_xml rg_json
```

To propose upstream **only after Johannes chooses to publish**: push this branch
(or a fork branch), then open a PR to `HisQu/RG_data:main` titled
“Support unified XML JSON export and reviewed known-error corrections”. Include
the failures, milestone recovery, first-occurrence collision policy, unresolved
editorial cases and test results from this proposal. Upload only converter code,
tests, valid error-list metadata and README changes. Do not add generated corpus
files. No push or PR has been performed here. Example commands for that later,
authorised publication, from `components/RG_data`:

```powershell
git push -u origin fix/json-from-unified-xml
gh pr create --repo HisQu/RG_data --base main --head fix/json-from-unified-xml --title "Support unified XML JSON export and reviewed corrections" --body-file <reviewed-PR-body.txt>
```

The body file should contain the review-ready points above, using real newlines.
Use a fork head instead if that is how Johannes chooses to contribute.

## Validation

The complete upstream branch passes **14 tests and 10 real-volume TSV subtests**,
including the fictional batch integration test. Final-branch regeneration produces
byte-identical volume JSON to the exporter commit used to start the baseline load. v2 focused tests and the
full-corpus import/segmentation dry run are recorded below. `just verify` was
attempted against an owned disposable MongoDB on 27043; unrelated concurrent
server-test import ordering initially stopped the full gate. No shared database
on 27018 was used. Final verification and baseline timing follow below.


Focused validation: v2 RG lint/types and **37 tests** pass; the generic seed
manifest's **4 tests** pass. Changed server files pass lint, formatting and types;
all **20 import contracts** pass. The full-corpus dry run checks **72,696 documents
and 238,316 segments in 37 chunks**, with **zero rejected chunks and zero
segment mismatches** (4.84 s). Web checks pass (**320 tests**); connector checks
pass (**239 tests**, one pre-existing skip); all converter-tool checks pass.
Live Codex completes the fictional `doc-1` tool call. Live Claude cannot
refresh its expired OAuth session and runs no tool; no login files were read.
The second `just verify` attempt passed lint/formatting and stopped at the
unrelated concurrent `tests/api/test_account_approval_routes.py:10` mypy import
export error. Final full-server test result and load time are appended below.


The baseline's first seed attempt loaded 30,000 documents and then reached the
seed HTTP client's 120-second timeout (**794.419 s**, including conversion and
partial load). A generic `--request-timeout-seconds` option now lets this load
wait 600 seconds per request; the default remains 120. Three focused transport
tests cover forwarding the explicit timeout, retaining the default and refusing
nonpositive values. The same idempotent recipe resumes the retained database;
no historical source, saved run, or shared test database is changed.


The full shared-working-tree server run completed: **707 passed, 14 failed,
150 setup errors, 3 skipped** (938.42 s). A representative setup error is
`threads.batches: Extra inputs are not permitted`: the long-running process had
imported its configuration classes before concurrent work changed the defaults.
A fresh targeted rerun of the three `test_ontology_term_details.py` tests passes.
The latest `just verify` attempt also sees unrelated in-progress syntax/lint errors
in `content/process/definition_values.py` and batch persistence. These global
checks are **not green**; no unrelated files were edited to make them pass.
The changed seeding files pass their focused lint/types checks; all seven focused
seed manifest/transport tests pass. The running baseline server has no auto-reload.

Cleanup: the owned `dmw-rg-baseline-verify` container and its disposable volumes
were removed after testing (**204.6 MiB** allocated data reclaimed). The MongoDB
image and final generation cache remain for reuse. The superseded
`conversion-a992b731980fdf1a` cache (52 MB) was removed afterwards by the
orchestrator. Baseline data stores are retained.


<!-- rg-baseline-timings:start -->
### Import-speed evidence

The timed requests below use 2,000 documents per chunk (the final chunk has 696).
“Confirmed documents” counts successful responses; the resume first rechecks the
30,000 documents retained from the interrupted attempt. Timings are server HTTP
request durations, not CPU profiles. The failed initial request hit the 120-second
client cap and is excluded from the successful-request timings. The resume cap
is 600 seconds; it will not be raised if a request times out.

| Attempt | Chunk | Input records | Confirmed documents | Request seconds |
|---|---:|---:|---:|---:|
| initial | 1 | 2,000 | 2,000 | 39.391 |
| initial | 2 | 2,000 | 4,000 | 43.506 |
| initial | 3 | 2,000 | 6,000 | 60.288 |
| initial | 4 | 2,000 | 8,000 | 43.195 |
| initial | 5 | 2,000 | 10,000 | 43.299 |
| initial | 6 | 2,000 | 12,000 | 22.576 |
| initial | 7 | 2,000 | 14,000 | 26.700 |
| initial | 8 | 2,000 | 16,000 | 24.170 |
| initial | 9 | 2,000 | 18,000 | 30.678 |
| initial | 10 | 2,000 | 20,000 | 31.402 |
| initial | 11 | 2,000 | 22,000 | 65.278 |
| initial | 12 | 2,000 | 24,000 | 62.796 |
| initial | 13 | 2,000 | 26,000 | 70.106 |
| initial | 14 | 2,000 | 28,000 | 57.138 |
| initial | 15 | 2,000 | 30,000 | 39.916 |
| resume | 1 | 2,000 | 30,000 | 183.783 |
| resume | 2 | 2,000 | 30,000 | 13.726 |
| resume | 3 | 2,000 | 30,000 | 14.682 |
| resume | 4 | 2,000 | 30,000 | 12.538 |
| resume | 5 | 2,000 | 30,000 | 13.750 |
| resume | 6 | 2,000 | 30,000 | 12.610 |
| resume | 7 | 2,000 | 30,000 | 12.443 |
| resume | 8 | 2,000 | 30,000 | 15.712 |
| resume | 9 | 2,000 | 30,000 | 14.361 |
| resume | 10 | 2,000 | 30,000 | 13.637 |
| resume | 11 | 2,000 | 30,000 | 12.594 |
| resume | 12 | 2,000 | 30,000 | 14.477 |
| resume | 13 | 2,000 | 30,000 | 17.761 |
| resume | 14 | 2,000 | 30,000 | 15.499 |
| resume | 15 | 2,000 | 30,000 | 12.197 |
| resume | 16 | 2,000 | 32,000 | 33.147 |
| resume | 17 | 2,000 | 34,000 | 33.423 |
| resume | 18 | 2,000 | 36,000 | 30.849 |
| resume | 19 | 2,000 | 38,000 | 30.747 |
| resume | 20 | 2,000 | 40,000 | 35.264 |
| resume | 21 | 2,000 | 42,000 | 36.086 |
| resume | 22 | 2,000 | 44,000 | 32.529 |
| resume | 23 | 2,000 | 46,000 | 40.338 |
| resume | 24 | 2,000 | 48,000 | 38.950 |
| resume | 25 | 2,000 | 50,000 | 39.248 |
| resume | 26 | 2,000 | 52,000 | 307.355 |
| resume | 27 | 2,000 | 54,000 | 344.389 |
| resume | 28 | 2,000 | 56,000 | 436.733 |
| resume | 29 | 2,000 | 58,000 | 397.008 |
| resume | 30 | 2,000 | 60,000 | 446.819 |
| resume | 31 | 2,000 | 62,000 | 379.283 |
| resume | 32 | 2,000 | 64,000 | 434.768 |
| resume | 33 | 2,000 | 66,000 | 405.162 |
| resume | 34 | 2,000 | 68,000 | 76.974 |
| resume | 35 | 2,000 | 70,000 | 49.695 |
| resume | 36 | 2,000 | 72,000 | 50.179 |
| resume | 37 | 696 | 72,696 | 42.314 |

These measurements extend the existing [corpus import-speed roadmap item](../roadmap-inputs.md)
(`docs/roadmap-inputs.md:54`); disk synchronisation is off in this run. Machine-readable
[chunk timings](records/rg-baseline-chunk-timings-2026-10-20.jsonl) preserve
completion times in UTC. They contain counts/timings only, with no corpus text.

Cheap source inspection confirms whole-corpus work on each request:
`server/src/dmw/content/services/corpora.py:378` calls `read_corpus_state`;
`content/corpus/corpus_repository.py:83–91` enumerates every document, reads its
blob and parses the full stored document/segment tree. Planning rebuilds the
key map and scans the kept documents at `content/corpus/import_planning.py:104–128`.
The import-permission check also enumerates/sorts document files even for its
one-document page (`api/routes/content/corpora.py:193`,
`content/corpus/corpus_repository.py:160–164`). This is confirmed scaling work,
not a profile proving how much of the measured delay each step costs.
The Git writer explicitly rewrites only changed directories
(`content/versioning/pygit2_store.py:290–334`); inspection does **not** support a
claim that it rewrites every blob or rehashes the whole corpus. No import-speed
code was changed for this task.

<!-- rg-baseline-timings:end -->


## Completed local baseline

**Completed baseline:** 72,696 documents, 41 project items, and no saved Threads.
Every persisted document's text and metadata and all **238,316 stored segments**
were compared directly with RG_data's regenerated JSON: **zero missing documents
and zero text, metadata or segment mismatches**. Corpus Git head:
`42475e832e085fcb397f896a105504b7c72b6931`.

**Load time on this PC:** **83 min 15 s wall time**, including the interrupted
attempt and the operational pause to add the explicit timeout option. The seed
processes ran **4,910.668 s** in total: **794.419 s** before the initial 120-second
client timeout, then **4,116.249 s** for the successful idempotent resume.
The successful resume rechecked retained chunks before adding the remainder;
this is not an uninterrupted clean-load benchmark. The longest successful
request was **446.819 s**; no request exceeded the 600-second cap on the resume.
The full sequence below also records the later drop in request time rather than
claiming monotonic growth or a measured cost breakdown.

The database check found **1 project, 1 fictional user, 2 content collections,
72,737 item-location records (72,696 documents + 41 items), and 0 Threads**.
The container `dmw-rg-baseline` and both owned servers are **stopped**. The
`dmw-rg-baseline-data` volume and the host file stores are retained for restart.

Final focused recheck: all **37 RG tool tests** and **7 generic seed tests** pass;
RG lint and types pass. The commit-time `just verify` attempt and cleanup are
recorded in `.local/rg-baseline/verify-at-commit.log`. Its unrelated failure is
reported in the commit message. No import-speed implementation was changed.

The commit-time gate passed core-boundary and server lint, then stopped on
formatting in unrelated `tests/content/test_source_scopes.py:28` and
`tests/threads/test_batch_runs.py:369`. No baseline import-speed code was changed.
The second disposable verification container and its volumes were removed too.
