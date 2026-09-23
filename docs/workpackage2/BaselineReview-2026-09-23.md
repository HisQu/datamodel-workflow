# Refactor baseline review: 2026-09-23

Johannes requested real local corpus data, a check of Patrick's latest work, and
recovery of useful Lotta contributions through short PRs against `dev`. He also
explicitly selected a read-only Core view using the existing ontology viewer.

## Baseline and ownership

The refactor branch incorporates DMW `dev` at `a31ab24` and Patrick's
`feature/merge-improvement` at `033dcb0`, preserving their commit history. The
original checkout remains separate. The latter reuses the ontology browser inside
merge review and supplies a graph-based model builder that the Core preview can
reuse. Frontend routines remain Patrick's implementation, with bounded integration
fixes and source selection rather than a replacement interface.

[PR #182](https://github.com/HisQu/datamodel-workflow/pull/182) carries those viewer
changes and fixes an observed lost-edit risk during TBox saving, missing relation
warnings, and duplicated recursive parent traversal. Its own head passed 29 backend
viewer/merge tests, 26 frontend tests and TypeScript checking. Both #181 and #182
are also incorporated into the refactor branch for local integration review.

Patrick's `feature/label-versioning` (`5d5c30e`) contains a multi-file plan, not a
completed multi-file DMW workflow. Its processor pin `82d55ac` removes
`mark_annotation_labels`, which DMW still imports at startup. Taking the branch
wholesale would break startup and add a global `*.ttl` ignore that hides fixtures.
These changes are intentionally excluded.

The processor implementation on `Ontology-Development/feature/harden-generation`
(`6890736`) is in [ontology PR #67](https://github.com/HisQu/Ontology-Development/pull/67).
It must be integrated with its consumer adapters and tested together; upgrading
only a dependency pin is insufficient.

## Core source and precise limits

The `core` branch remains at `ebb982a48ba0caa76fc6456d8fcbaba8fe0210d4`.
Its six explicit files are the source of truth for the local preview; see the
[module inventory and exact hashes](../workpackage1/CoreOntologyBaseline.md).
Patrick's six raw module files on `6890736` are RDF-isomorphic to these files.
They contain 1,048 triples in their explicit union, before external imports.

Each file must be parsed separately. Concatenating Turtle can rebind prefixes and
change identifiers. Preserve each module's exact source and SHA-256, and identify
the combined view as derived. A manifest hash identifies the selected files; it is
not a verified import-closure identity.

Three modules lack their own ontology declarations/import edges, FCO's imported
and declared ontology IRIs differ, and external imports are not pinned. The preview
therefore does not follow external imports or claim reasoning, SHACL, CQ or release
validation. Those responsibilities remain in [WP4](../Workpackage4.md) and
[WP7](../Workpackage7.md). Historical regest results retain their original versions;
showing Core does not silently migrate their semantics or change generation.

## Lotta's contributions

| Candidate | Decision and evidence |
|---|---|
| DMW README advice, `1e4b26b` | Recovered as [PR #181](https://github.com/HisQu/datamodel-workflow/pull/181), a small cross-platform private-dependency authentication guide with Lotta credited. It is separate from the broad, still-open `upgrade_haiu` PR #125. |
| DMW `feature/Codex-Harness`, `2d726ec` | Do not merge the three dependency-pin changes as a baseline update. They activate an unfinished upstream provider adapter without a matching lockfile. |
| GTA `2339766`, propagated through NER `09b014d` and OPA `17e9a35` | Preserve the adapter idea for a separate implementation package. It depends on sibling checkout paths and a tracked `node_modules` symlink, splits commands in a way that breaks spaced paths, lacks timeout/cancellation cleanup and uses inconsistent model identifiers. |
| Ontology `test_lotta`, `7bf5b0e`, version 0.1.1 | Keep as historical design evidence. All eleven declared classes/properties have successors in current FCO, but meaning and namespace changed. Undefined referenced terms prevent treating it as a replacement Core source. |

Lotta's old processing output supplies an important regression case: both the raw
and processed Turtle parse with 139 triples, yet every declared class changes from
`https://hisqu.de/ontology#…` to `http://hisqu.de/rg_ontology/…`. WP4/WP7 should test
identifier preservation, not just parse success or triple counts. Preserve this
source reference rather than copying an obsolete ontology into the live Core.

### Source provenance clarification

Johannes clarified that Lotta's task was provenance handling, rather than Codex
integration. The matching open assignment is [OPA #71](https://github.com/HisQu/OPA/issues/71):
every factoid must reference a passage and character range in the Mongo-stored
source revision, and those offsets must match the actual text. Related
[OPA #68](https://github.com/HisQu/OPA/issues/68) distinguishes source statements
from interpretations. Lotta's interpretation-policy changes (`8608cec`,
`102ee42`, `08202c7`, `a6d0adc`, `df1a6fa`, `50b500f`) are already ancestors of
both OPA main and DMW's pinned OPA revision `aa10d91`. They must be preserved,
not cherry-picked again. Prompt instructions alone do not prove passage validity.

No separate pushed script completing #71 was found in the inspected DMW/OPA and
ontology branches, Lotta's PRs or the related source-provenance paths. This is a
search finding, not a claim about unpublished local work. Patrick's merged
[DMW #142](https://github.com/HisQu/datamodel-workflow/pull/142) addresses a different
concern: recording NER/OPA versions and branch provenance. Existing open
[DMW #155](https://github.com/HisQu/datamodel-workflow/pull/155) also concerns execution
diagnostics/revisions and should not be presented as completion of factoid evidence.

WP2's exact text hashes and spans supply the foundation; WP11/WP20 must enforce
the factoid-to-source relationship against the selected revision and distinguish
source extraction from interpretation. Codex integration remains our own planned
provider-adapter work, as Johannes requested; the experimental pins are not adopted.

## Local corpus sample

The isolated database received 100 raw regests, 28 annotation versions and 15
ontology results from source Main. Twenty-five selected regests have related
records; 75 are genuinely raw-only so the default raw filter is useful. Three
candidate regests with invalid/incomplete relationships were excluded.

[The seed helper](../../scripts/seed_wp2_local.py) reads the source with direct
PyMongo, resolves Main's actual collection names, and writes only the fixed local
database. It preserves source BSON IDs, all selected versions and cross-record
links. It neither copies accounts/sessions/jobs nor overwrites local records.
Historic author IDs remain provenance identifiers; no local user is relabelled as
their author. The local report records IDs and per-document hashes under
`.local/wp2/seed-report.json`, without source connection credentials.

This is a usability sample, not an approved historian evaluation dataset or a claim
that old generated output conforms to Core. Johannes still approves evaluation
examples, competency-question expected answers and the historian rubric. CQs still
originate in translating the user's initial intent, then become reviewed tests.

## Remaining integration sequence

1. Review the small recovered-contribution and merge-viewer PRs against `dev`.
2. Review the Core preview and corpus usability in the isolated local instance.
3. In WP4, resolve ontology identities/import pins, build the shared snapshot
   resolver, and move consumers onto that contract. Replace preview-only loading
   when that resolver is ready rather than maintaining competing implementations.
4. Upgrade the processor together with annotation/guideline adapters and fixtures.
5. Add generation and publishing only after their respective workpackage gates.

The optional ODK checker/release pilot remains separate. No ODK tool is needed to
browse Core or read the local corpus.

## Verification of the integrated local baseline

423 offline backend tests and 33 frontend tests pass. Strict mypy passes across
14 foundation/preview source files; the pinned TypeScript 5.9.3 checker passes,
without changing CRA's existing compiler peer. Focused Ruff and syntax checks pass.
The live authenticated check covers the six-module manifest, exact hashes,
isomorphism of combined and source graphs, wrong-project/anonymous rejection,
historical viewing, random selection and opening raw/annotated/ontology examples.
Running the sample importer again produced zero inserts and left all 100 raw,
28 annotation and 15 ontology records unchanged. One local reader account remains.

Browser automation was unavailable. Component rendering and HTTP checks passed;
Johannes's final visual/usability review follows [LocalTesting.md](LocalTesting.md).

### Pull requests and remote CI

The integrated refactor is pushed as draft [DMW #183](https://github.com/HisQu/datamodel-workflow/pull/183),
targeting `dev`. Review the smaller [authentication guide #181](https://github.com/HisQu/datamodel-workflow/pull/181)
and [Patrick viewer integration #182](https://github.com/HisQu/datamodel-workflow/pull/182)
first. All three remain open; none has been merged into `dev`.

Remote static checks pass for #181 and #182. The #183 frontend job, including
behavioral tests and TypeScript checking, also passes. Its Windows and Linux
backend jobs stop during dependency installation: the runners cannot authenticate
to private HisQu repositories, beginning with GTA. The repository currently has no
configured Actions secrets. Backend tests therefore have local passing evidence,
but no remote passing result yet. See the [initial CI run](https://github.com/HisQu/datamodel-workflow/actions/runs/35838961348).

Before merging #183, provision repository-approved, read-only CI access to the four
pinned Git dependencies in [tests/requirements.txt](../../tests/requirements.txt)
(GTA, MongoDBAPI, Ontology-Development and ontology-merging), wire that credential
into the dependency-install step, and rerun both backend jobs. Keep credentials in
Actions secrets; the local developer login is not copied into CI. Do not remove
these real dependencies or weaken the offline test boundary to make CI green.
