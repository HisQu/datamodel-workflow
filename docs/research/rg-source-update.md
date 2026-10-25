# RG source update, 20 October 2026

Historical review: the later [RG_data proposal](rgdata-proposal-2026-10-20.md)
supersedes the fallback and draft patch below. It recovers 104 milestone regests,
applies reviewed known-error fixes, and records corrected comparison counts.
Keep the earlier measurements below as the record of that run.

## Sources and method

Old: `legacy/corpus/RG_data` at `19056a1` (1 July 2026), read-only.
New: `components/RG_data`, cloned from `git@github.com:HisQu/RG_data.git`, branch
`main`, at **`335bd2dcead037e54e0636458c79221afe72f275`** (1 October 2026).
No source repository was pushed. `rg_json/` is unchanged across these 12 commits;
updating the clone without changing the input format would load stale data.

Read the root README, `rg_xml/README.md`, `rg1-10_tag_info.xlsx`, the error list,
all `src/rgdata` readers/exporters, and the conversion scripts at that revision.
The XML README says 1 January 2026; the workbook says 1 October 2026. These are
source labels, not the Git publication dates. The XML overhaul landed on
22?23 September, followed by the 1 October split correction.

Count the direct `petentenvita` children and their direct `regest` children.
Compare old JSON keys with XML IDs, keeping the first duplicate occurrence as the
DMW converter does. Compare the exact DMW document text: head, newline, then each
subentry/regest on its own line. For XML only, collapse layout whitespace inside
each part using upstream's `normalize_text` rule. The second comparison collapses
all document whitespace, including boundaries. No index text is included. Counts
below can be reproduced with `dmw_rg.convert`; its manifest and findings preserve
input SHA-256 digests, converter version and source commit. Text stays in ignored
local conversion files; this report uses IDs and markup, without regest quotations.

## Per-volume comparison

?Changed? means changed document text among old keys, including changed line
boundaries. ?Flat? ignores whitespace and line boundaries. XML regests include
empty regests and duplicate-ID occurrences; emitted segments do not.

| RG | Old entries | XML entries / unique IDs | Old subentries | XML regests | Changed | Share | Flat changed |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | 3,845 | 3,845 / 3,845 | 5,589 | 4,073 | 3,029 | 78.78% | 999 |
| 2 | 10,076 | 10,076 / 10,076 | 15,594 | 10,232 | 3,466 | 34.40% | 2,443 |
| 3 | 2,298 | 2,298 / 2,298 | 3,516 | 2,371 | 791 | 34.42% | 554 |
| 4 | 15,046 | 15,046 / 15,046 | 42,001 | 15,084 | 14,257 | 94.76% | 7,485 |
| 5 | 9,570 | 9,570 / 9,570 | 22,053 | 9,688 | 8,290 | 86.62% | 4,737 |
| 6 | 6,012 | 6,014 / 6,013 | 12,707 | 6,024 | 5,522 | 91.85% | 2,325 |
| 7 | 2,938 | 2,939 / 2,938 | 5,579 | 2,944 | 2,858 | 97.28% | 1,097 |
| 8 | 5,984 | 5,984 / 5,984 | 13,386 | 5,990 | 5,122 | 85.59% | 5,122 |
| 9 | 6,307 | 6,307 / 6,307 | 13,538 | 6,307 | 3,997 | 63.37% | 3,808 |
| 10 | 9,994 | 10,619 / 10,619 | 18,647 | 30,318 | 9,994 | 100.00% | 9,994 |
| Total | **72,070** | **72,698 / 72,696** | **152,610** | **93,031** | **57,326** | **79.54%** | **38,564** |

All old keys survive. Volumes 1?5 and 7?9 have identical ID sets. RG 6 adds
`10600034`; RG 10 adds 625 IDs (`11010000`?`11010624`). No IDs were removed or
renamed relative to old JSON. The duplicate XML IDs `10600077` and `10700081`
each hold two different texts. DMW reports `duplicate_key` errors and keeps the
first, rather than silently overwriting them. These need upstream review.

Of the changed documents, 18,762 become equal when whitespace and boundaries are
ignored. The overhaul commonly consolidates former sublemmas into one regest,
with dash-separated notices inside it (for example `10400001`, `10600002`).
Do not treat the large reduction in segment count as missing petitioner entries,
or invent splits at every dash. Inline brackets now survive; the old
`rg_XML_to_json.clean_text` removed square brackets and uncertainty marks.
Examples to inspect locally: `10800001` (brackets), `10100002` (layout), and
`11000001` (names formerly excluded from the head). Tag normalisation alone need
not change prose. RG 10 changes every old document: the former converter skipped
name tags in the head, whereas the new XML carries them in its text.

## RG 10 heads and RG 2 appendices

Old JSON has **5,610** RG 10 entries with no subentries, their text stored in the
head. The September XML overhaul already reduces this to **11** entries without
regests (`c6415b9`, 30,307 regests). The final `335bd2d` correction gives those 11
explicit heads and one regest each: **0 head-only entries**, 30,318 regests.
Example fixed IDs: `11000332`, `11000837`, `11002178`, `11003923`, `11010132`.
Thus the October fix addresses 11 residual cases, not all 5,610 on its own.

All **568 `_AM_` IDs** in RG 2 remain separate petitioner elements under their
original IDs, including `10208693_AM_336` and `10208693_AM_54`. They still occur
out of numeric order and are retained as separate DMW documents. Neither the
new source nor this adapter attaches them to another entry.

## What the XML preserves

The common structure is `petentenvita/head/regest`, with stable IDs and permalinks
at each level. The workbook's totals agree exactly with the measured 72,698 heads
and 93,031 regests. It also documents `nam`, `nam1`, `nam2`, `person/name/beiname`,
`nameOri`, `geoBezeichnung`, `ort`, `ort1`, `ort2`, dioceses, orders, patron saints,
dates and archival references. RG 10 alone has print-page `seite` markers.

RG 1?9 each embed `personenindex` and `ortsindex` containers. Where populated,
`person/@id`, `ort/@id` and `lemmaID` link index entries to petitioner IDs; external
`rg_xml/Personenindizes` and `rg_xml/Ortsindizes` hold the registers too. These
are index references, not proof of entity identity. The old JSON flattened away
markup and links (apart from RG 10's partial entity arrays). The DMW text output
still deliberately contains only direct head/regest prose: flattening the entire
petitioner element would pollute it with index names and lists of referenced IDs.
The original XML and input digests remain the reference for future annotations.

`List_of_errors_RG.json` is a manually curated list, not an executable correction
pipeline. It is **not valid JSON** at this revision (unescaped XML attribute quotes
at line 122). It describes encoding, spacing and head/sublemma errors. The new
conversion does not apply those suggested corrections: five replacement characters
remain, reported by the existing findings mechanism.

## Conversion and NFR-17

`rgdata` 0.1.0 exports TSV and Germania Sacra TSV only. Its `rows_from_root` searches
for `eintrag` and `lemma`, not `petentenvita`; running its actual reader on the new
`rg1.xml` produces **zero rows**. The old JSON scripts likewise target `lemma/reg`
or TUSTEP `eintrag/ein_2`. `convert_RG_into_xml.py` converts INCEpTION XMI into
NER-training XML; it is not a reader/exporter of the new DHI XML. None can supply
correct head-plus-subentry JSON from this revision. Installing a pinned wheel
would therefore not solve this task.

The authorised fallback adds only a streaming reader for the unified structure
to `tools/rg`, using the source's regest boundaries and upstream whitespace rule.
All composition, findings, samples and output files reuse the existing converter.
Legacy JSON remains supported. Converter **1.1.0** preserves the manifest format,
adds `source_commit`, and retains per-file byte counts, digests and output counts.
The preparation cache includes revision, input digests and converter version.
`prepare` prefers unified XML; older XML schemas fall back to the clone's JSON.

Proposed upstream change: [rgdata-unified-xml-json.patch](records/rgdata-unified-xml-json.patch),
based on the pinned commit above. It teaches the upstream reader the unified
schema and adds `rgdata export json-lines`, preserving duplicate-ID occurrences.
The patch includes a fictional regression test, applies cleanly, and is **not
applied to RG_data, committed there, pushed, or opened as a PR**. Once accepted,
pin that upstream commit and replace the fallback with the package's exporter.

## Sanity counts and Germania Sacra

The checked-in GS CSVs really contain the README's **72,112 headers / 163,522
sublemmas**. They describe another export (README: May 2025, older source files),
not acceptance targets for the September XML boundary model.

The new XML's raw 72,698 entries exceed GS by 586: **568 RG 2 appendix entries
plus 18 additional RG 10 entries**. Its unique-ID count is **72,696**, 584 above GS.
Against GS's ID set there are 586 additions and two absences, `10600677` and
`10700681`; the new XML instead duplicates `10600077` and `10700081`. This is
consistent with ID errors, but requires upstream confirmation, not local renaming.
Examples of the 18 extra RG 10 IDs: `11003530`, `11003923`, `11010141`.

Old conversion: 72,070 documents, **152,610 source subentries / 152,609 nonempty
subentry segments**. The earlier 152,609 figure counts emitted segments, excluding
one empty source subentry. Relative to GS's 163,522 sublemmas, the raw old JSON
has +572 in RG 2, ?3 in RG 6, ?1 in RG 7 and ?11,480 in RG 10: net ?10,912.
The old RG 10 file stops at 9,994 IDs, while GS has 10,601 and current XML 10,619;
this is a source/conversion gap, not solely a changed segmentation rule.

New conversion: **72,696 documents**, 93,029 source regests after dropping the
second occurrence of each duplicate ID, **92,820 nonempty subentry segments**
(209 empty regests), 72,696 head segments. Some empty regests are overlap markers (`id="ov?"` or no ID), rather than
numbered notices; they remain counted as source parts and create no text segment.
The raw XML has 93,031 regests, **70,491
fewer than GS**. Most of the decline is the new RG 1?9 boundary structure; the
rise in RG 10 cannot offset that. Source entries, unique keys, source parts and
nonempty emitted segments must not be conflated.

## Saved runs

The deterministic new sample was regenerated under `.local/rg-source-update/`:
**361 documents**, the existing 40-per-volume rule for RG 1?9 plus `10600302`.
No sample text was committed. Seed process items and saved-run files were untouched.

`01-build-annotation-guideline.json` names no corpus documents and has no source-text
mismatch. **`02-modelling-rg6-10600302.json` is incompatible**:

- Key: `10600302`.
- Recorded version: `01a15814-a3a9-773c-b0f4-6156f5addcfb@1c5036d8240a15202b60349e146555c66d611e9e`.
- Recorded text: `sha256:643af5828dee40f471d8111a71bff492d2d728c63f8a405f2c5d42f324bd6cd5`.
- New text: `sha256:12dce55d9b8d48ceb7d70dc9eb79876dee69044059bdf304df23f7b315b99c06`.

The saved-run importer correctly refuses this mismatch. Stop at that boundary:
the parent/Johannes decides whether to keep the historical corpus version or record
a new run. Do not rewrite its hashes, annotations or example text. Pointing
`RG_DATA_DIRECTORY` at the new clone changes the corpus input, but does not make
that historical run compatible. Keep the legacy default until this decision.

## Reviewed corpus update

See [the demo walkthrough](../demo/rg/README.md#reviewed-source-update-fr-corpus-3)
for the measured full-corpus update and the available review/history tools.

## Verification

`just check` passed with exit code 0 and
`DMW_TEST_MONGO_URL=mongodb://127.0.0.1:27018`.

The converter's 41 tests cover unified XML, source selection, malformed/obsolete XML,
markup/index exclusion, deterministic output and existing JSON behavior. The full
new conversion passes the server dry run: 72,696 documents, 238,212 segments, zero
rejected chunks and zero segment mismatches. The proposed upstream patch passes
`git apply --check` and its regression test in an isolated copy; RG_data stays clean.
The live Codex ACP check completes with the fictional `doc-1` tool call. The live
Claude ACP check cannot authenticate: its OAuth session expired and could not be
refreshed; no tool call ran. This does not affect the offline RG conversion.
