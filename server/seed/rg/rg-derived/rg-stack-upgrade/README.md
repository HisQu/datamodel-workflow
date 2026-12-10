# RG stack upgrade: a targeted seed (built provisionally, awaiting acceptance)

Daniel Motz released FCO 0.12.1, FCX 0.6.0 and RGO 0.17.1 (HisQu/Ontology-Development, branch
`core`, release commit `d09c2c8a` for FCX 0.6.0; the six module files are identical at `core`'s
head `a2a083d5`). Johannes, 9 Dec 15:07: "Pls get all of them addressed and done".

This seed moves a project that holds the RG seed's items (FCO 0.8.1, FCX 0.3.0, RGO 0.11.0 at
`core@7aeaad70`) and the RG demo examples' (`../rg-demo-examples`) to the new stack, and
nothing else. Every item it holds is named in `seed.json`
by the version (Git blob) the project must hold before it, so it never overwrites a version
someone made on the server; it stops before writing anything if one differs. Its items are
complete item files with the same IDs as the RG seed's. The two items it retires are removed at
whatever version the project holds (the loader checks versions only of the items it moves, as
for `../../render-retirement`); the removal goes through the same review. RG's view profile is
moved over the version `../../view-profile` brings, so load that one first where it has not been
loaded.

It is loaded as one change set. Its review shows the term changes as conflicts (terms removed,
renamed and redefined that RG's items use), so the load leaves the change set open in Reviews,
and a curator acknowledges them and merges it there. After a
curator has merged it on a server, its items replace the RG seed's own (`../items`,
`../../items`) and that merge is recorded in `../history`, as on 30 Nov for `rg-core-repin`;
until then the RG seed stays at the 0.11.0 base, and this folder is the one place the upgrade
lives.

**Licence.** Each pin records the licence its file declares, never a fixed one; Daniel is
moving to a licence without ND (Johannes, 9 Dec 15:47), and the pins take it from his next
release's files. At `d09c2c8a` the modules declare CC BY-NC-ND 4.0 (FCO, FCX and RGO's
`rgo_core.ttl`, whose licence covers RGO's three part files). Beside it, Daniel Motz granted DMW a permission (Johannes, 9 Dec 2026, 15:34,
relayed by the orchestrator: Daniel "grants the permission to the DMW to use the Ontologies for
our projects purposes"): the use of FCO, FCX and RGO within the HisQu projects in DMW, not the
publication of a changed version without his review. The pins artifact's description records
it. Today's pins schema has no field for it and refuses unknown fields; the sibling package
`import-licence-checks` adds one (`permission`: `granted_by`, `granted_on`, `reference`), and each of
Daniel's six pins takes it once that lands on `origin/v2`.

## What it moves

1. **The six modules and their pins** (`items/ontology-modules`, `items/artifacts`), written as
   DMW's import writes them (`with_upstream_file` and the canonical item codec): Daniel's
   triples unchanged, stored as canonical Turtle. The pins name the release commit, each
   file's SHA-256, each item's SHA-256 and the licence its file declares. The import does not
   yet refresh licences and names (the sibling package `import-licence-checks` adds that), so
   both are written here by hand: "FCO 0.12.1", "FCX 0.6.0" and "RGO 0.17.1: core".
2. **The removed terms renamed in RG's items**, by upstream's own tool and table, read-only
   (`src/tools/rename_iris.py --sets core,vitapart`, `src/tools/migration/retired-terms.tsv`):
   `rgo:Diocesis` → `rgo:Diocese` in the view profile, the label list and the guideline;
   `rgo:Regesta`/`rgo:hasRegesta` → `rgo:Regest`/`rgo:hasRegest` in the conventions, the shape
   "RG date records" and the two fictional test data; `rgo:LitigationEvent` → `rgo:LitigationState`
   as the litigation label's term (the table: "Retype the node"), in the label list and the
   guideline. Kept on purpose: the guideline's quoted scope note that `rgo:VacancyByDeath` and
   `rgo:fillsVacancy` were replaced (history, not a use), and `fcx:statedDate` where RG's shape
   forbids it and its test data that must fail writes it (runs still write retired terms,
   Daniel's D-32). The guideline is built by "Build the annotation guideline"; its review lists
   it as built from a changed module, to build again after the merge.
3. **Dates on the source citation** (Daniel's D-6; the table's row for `fcx:statedDate`; profile
   rule 2.9): each date of a regest is a date record on one `rgo:SourceCitation`, linked from
   the regest by `rgo:hasSourceCitation`, with its Fundstellen by `rgo:hasLocationInArchive`. The
   conventions' two date lines say so; the shape "RG date records" asks a citation, not a
   regest, for its date (still a warning) and keeps forbidding `fcx:statedDate`; both
   fictional test data carry their dates on citations (the eight expected violations are
   unchanged); the question "Which notice claims carry a dating fragment…" follows
   `fco:hasSource/rgo:hasSourceCitation/fcx:dateRecord`, with the same expected rows.
4. **The worked vitae** (Daniel's D-8, D-12 to D-14, D-17, D-31, D-33). RG III 01482 and
   RG VI 02029 take Daniel's migrated files (`src/ontology/mockup/rgi_RG_III_01482.ttl`,
   `rgi_RG_VI_02029.ttl`), triples unchanged, each with its pin moved; their inputs are
   unchanged, as every input line is still one of the file's fragment texts. RG IX 00109 and
   RG IV 06680 leave the instance-data pool (`retired`): upstream has no migrated file for
   them, only the constructed illustrations of `rgi_constructed.ttl`, whose header says "not
   extraction results … Do not cite anything in this file as a finding", and regest IX 00109/2
   was invented (orchestrator, 9 Dec: option A). Their versions stay in the project's history.
5. **The demo's worked vitae and their skill** (`demo-items`, over the versions
   `../rg-demo-examples` holds, which live RG holds; Daniel's D-8 names them). RG III 01482
   and RG VI 02029 as in point 4; RG IX 00185 takes Daniel's own direct encoding
   (`rgi_RG_IX_00185.ttl`), which replaces the one DMW adjusted from his earlier `rgx:` profile,
   and drops "adjusted" from its name. The skill `rg-worked-vitae` names it so, takes the date
   rule from the profile (rule 2.9) instead of restating it (D-8), says that a claim's
   participants are mentions (rule 5.10), and names the petitioner as the profile does
   (rules 4.9, 6.1, 6.8): its old point 7, "a papal mandate … names none", contradicted
   Daniel's IX 00185, where both persons of the head petition. The skill states these rules
   itself, without the profile's rule numbers: the project's profile is still the older one
   (see "Not moved yet"). The three steps that pin the skill and the three Workflows that pin
   those steps move with it, only their pins changed, as `../rg-extraction-draft` moved them
   (review round 1, P2-1).
7. **The view profile on mentions and status** (after the package regest-view-mentions, on
   `origin/v2` at `cf6fb6524`; the example is fco-viewer `dmw-view/examples/rg-view-profile.json`
   at the pinned `d0cd869`): `mention_path` (`fco:refersToEntityAttestation`, then
   `fco:attestsEntity`), `mention_successor` (`fcx:supersededBy`) and `statements.status`
   (`fcx:hasStatus`, with `fcx:candidate` unmarked). Its diocese group names `rgo:Diocese` only
   (orchestrator, 9 Dec, again after review: RGO 0.17.1 no longer declares `rgo:Diocesis`, and
   DMW refuses the merge of a view that names a term its model lacks, DV-3). The example also
   keeps `rgo:Diocesis`, which runs written before RGO 0.16 still use (Daniel's D-32); in DMW
   those runs' dioceses still group under Places by `fco:Place`, without the diocese colour.
   `tests/seed/test_rg_view_admission.py` judges this profile as the merge does.
8. **The regest's head on its source citation** (package regest-header-citation): the view reads
   a text's date and archive on what the text cites, where the profile names the path there;
   RG's names `texts.citation_path` (`rgo:hasSourceCitation`), as the example at the pinned
   view does, so each regest heads with its citation's date and Fundstellen (rule 2.9).

## Not moved yet

Moved since by `../rg-daniel-import` (9 Dec): the profile at `core@a2a083d5`, pinned and
bound by role, the skill on its terms, and the conventions' rules below.

The extraction profile ("Extraction profile for the Repertorium Germanicum", HisQu/Ontology-
Development `core@5fbe063`, `src/guide/extraction.md`) and the skill `rg-extraction-profile`
that reads it stay as `../rg-demo-examples` holds them. That profile is older than this stack:
its rule 2.9 puts a date on the Fundstelle, where the conventions and the shape moved here put
it on the source citation, and it names terms the new modules no longer define
(`fcx:statedDate`, `rgo:maritalStatus`, `rgo:holyOrder`, `rgo:ecclesiasticalStatus`,
`rgo:statusHolder`, and three interpretation types now in `fcx:`). The skill asks for
`fco:hasCoherenceContext`, which profile rule 1.5 now says is derived, not written. Both move
with step 4 (Daniel's D-5: bind his profile as RG's guideline rather than keep a copy), which
also takes the conventions' other rules that his profile changed (mentions in a claim's slots,
`rgo:concernsBenefice`, a lawsuit as a state, no recorded `fcx:hasStatus`).
6. **The competency questions on the mention pattern** (Daniel's D-33: a claim's participants
   and benefices are mentions; D-14: the person takes part as `rgo:grantee`, the event names its
   benefice by `rgo:concernsBenefice`). "Which petitions were made on behalf of someone other
   than the petitioner…" reaches each person from the mention through its attestation
   (`fco:participatingActor/fco:refersToEntityAttestation/fco:attestsEntity`), with the same
   expected row. "Which notice claims carry a dating fragment…" asks only for claims that
   assert an event or a state: since FCO 0.12 mentions and entity attestations (an
   `fco:Factoid`) name their fragment too. The fictional petitions are rewritten in that
   pattern (proxies, one attestation per entity, mentions on their own words); the fictional
   claim without its source takes a mention, and its attestation a source, so the claim stays
   the one violation. The other four questions have no query yet.

## RG's checks before and after

DMW's own model checks, as a change set runs them (`tests/seed/seed_checks.py`, with this
seed's items in place and its retired items gone):

| | Base (RGO 0.11.0) | Modules only (step 1) | This seed |
|---|---|---|---|
| Consistency (OWL 2 RL) | pass | fail, 50 contradictions (the four vitae: 27, 4, 4, 15) | pass |
| Unsatisfiable classes | pass | pass | pass |
| RG claims and provisions | pass, 3 warnings | pass | pass, 1 warning (RG III 01482's provision names no petitioner) |
| RG date records | pass | pass | pass |
| Runnable questions (2), test data (3) | pass | pass | pass (on the mention pattern) |

The demo's three vitae are among the checked data once this seed loaded; they pass too.

Load it into one project by its ID:

```
just deploy-load https://<domain> seed-rg-stack-upgrade <email> <RG project ID>
```
