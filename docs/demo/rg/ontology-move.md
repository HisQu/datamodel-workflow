# Moving the RG project to Daniel Motz's ontology stack

Status: **the migration plan in section 4 is superseded by
[phase 3](ontology-move-phase-3.md) (2026-10-21)** and kept here as history. Johannes
decided that the RG model builds on Daniel's draft only (FCO 0.7.0, FCX 0.1.4, RGO 0.5.0
at `d084bada`, unchanged): no old core and no bridge; old runs stay readable through
their versions in the history; deviations from Daniel's versions stay open proposals.
Section 5 records his answers. Phase 2 (2026-10-20/21) ran on the earlier provisional
answers: [ontology-move-phase-2.md](ontology-move-phase-2.md). Sections 1 to 3 (inventory
and term mapping) stay valid as analysis; the mapping is frozen reference data.

Decision being carried out: the RG path builds on branch `rgo-0.5.0-rg-vi-02029` of
`HisQu/Ontology-Development`, commit `d084badac5d580a3077d4bf033b3ecd6d304f35c` (Daniel
Motz, 2026-10-14), pinned by commit and repinned when Daniel tags a release
([roadmap-inputs.md §7](../../roadmap-inputs.md);
[statement](../../sources/johannes-intent-2026-10-20.md#the-ontology-base-for-the-rg-path-same-day-verbatim)).
DMW's output must be "a full fledged ontology", with examples for a regest "or maybe even a
full petitioners vitae" ([statement](../../sources/johannes-intent-2026-10-20.md#the-ontology-as-the-output-and-daniels-stack-same-day-verbatim)).

The full term mapping is machine-readable beside this file:
[ontology-move-mapping.csv](ontology-move-mapping.csv). The analysis ran read-only on a
clone in `../.local/ontology-dev/` (scripts in its `scripts/` folder, not in v2), with
rdflib 7.6.0, pyoxigraph 0.5.12 and DMW's check engine taken from a snapshot of `HEAD`
(`3d3ff606`), not from the shared working tree.

## 1. Daniel's stack at `d084bada`

### 1.1 Modules

`src/ontology/` holds six modules. `catont.sh` concatenates them into one `combined.ttl`;
only three files carry an ontology header.

| File | Ontology IRI · version IRI | `owl:imports` | Classes · object p. · data p. · individuals | Triples |
|---|---|---|---|---|
| `fco.ttl` (FCO, Factoid Core Ontology) | `https://hisqu.de/fco` · `…/fco/0.7.0` | PROV-O, Web Annotation | 22 · 22 · 4 · 0 | 540 |
| `fco_extraction.ttl` (FCX) | `https://hisqu.de/fcx` · `…/fcx/0.1.4` (`versionInfo` "0.1.4-mockup") | `fco#`, PROV-O, HiCO | 3 · 5 · 5 · 5 | 213 |
| `rgo_core.ttl` (RGO) | `https://hisqu.de/rgo` · `…/rgo/0.5.0` | PROV-O, Viewsari, `fco#` | 1 · 1 · 0 · 10 | 150 |
| `rgo_bibliography.ttl` | none (part of RGO) | none | 5 · 5 · 0 · 0 | 89 |
| `rgo_events.ttl` | none (part of RGO) | none | 28 · 15 · 2 · 30 | 877 |
| `rgo_geo.ttl` | none (part of RGO) | none | 1 · 2 · 0 · 0 | 39 |

That is 121 classes and properties of its own (FCO 48, FCX 13, RGO 60) and 45 individuals:
FCX's four assertion statuses and the Julian calendar; RGO's HiCO interpretation types and
criteria (5 + 3, in two SKOS schemes), roles (`petitioner`, `litigant`, `plaintiff`,
`defendant`, `abbreviator`), holy orders, ecclesiastical statuses, marital statuses,
currencies and 12 vacancy reasons. Four RGO terms are deprecated (`VacancyByDeath`,
`fillsVacancy`, `paymentAmount`, `paymentCurrency`). All files are CC BY 4.0.

**Namespaces.** `fco:` `https://hisqu.de/fco#`, `fcx:` `https://hisqu.de/fcx#`, `rgo:`
`https://hisqu.de/rgo#`, instances `rgi:` `https://hisqu.de/rgi#`. FCO's does not resolve
yet (roadmap); DMW never fetches them anyway (content D-8). The old `https://hisqu.de/ontology#` (`rg:`) is retired upstream ("D-1 Namespace split-brain.
Resolved (rgo 0.3.0)", `src/ontology/mockup/README.md`).

**Annotation conventions.** German and English `rdfs:label`; definitions in
`obo:IAO_0000115`, usage examples in `obo:IAO_0000112`, both in German and English;
`skos:scopeNote` and `skos:editorialNote` for modelling notes; `rdfs:isDefinedBy` the
ontology. **Register forms** (DMW's "trigger" role) are `skos:altLabel@la`: 73 of RGO's 75
`altLabel`s are Latin forms such as `vac. p. o.` or `gr. expect.`; only `rgo:petitioner` has a
German and an English synonym. There is no `stringInRG`. RGO maps outward with
`skos:closeMatch` to CIDOC CRM and FactGrid, and names the historians' ontology in prose
("Mirrors bezieht_sich_auf_kirchliche_Institution"), not by IRI.

### 1.2 What the stack models

- **Source structure (RGO bibliography).** `rgo:PetitionerVita` (also an
  `fco:CoherenceContext`) has a `rgo:PetitionerVitaHead` and `rgo:Regesta`; each is an
  `rgo:RGStructuralElement` and an `fco:Fragment`; `rgo:hasLocationInArchive` points to an
  `rgo:CurialUnitOfTransmission`.
- **Entities, in four layers (FCO).** `fco:Mention` (a span, also an `oa:Annotation` with
  quote and position selectors) → `fco:EntityAttestation` (local to one fragment) →
  `fco:EntityEvidenceSet` (across fragments) → `fco:EntityIdentificationAssertion` (a
  revisable link to a canonical or external entity). No `owl:sameAs`.
- **Claims (FCO, RGO events).** `fco:Factoid` `fco:assertsEvent` or `fco:assertsState`;
  events and states attach people only through `fco:Participation`
  (`fco:participatingActor`, `fco:inRole`). Benefices are roles (`rgo:Benefice` ⊑
  `fco:ActorRole`). Events relate to states with `fco:initiates`, `fco:terminates` and
  `fco:acknowledges`; clauses with `rgo:hasLegalClause` and `rgo:setsAside`.
- **Lifecycle and runs (FCX).** `fcx:hasStatus` (`candidate`, `validated`, `rejected`,
  `superseded`), `fcx:Adjudication`, `fcx:ExtractionRun` (a PROV activity and a HiCO
  interpretation act), `fcx:supersededBy`.
- **Dates (FCX).** Only stated dates: `fcx:statedDate` on the regest, an EDTF literal
  (month precision allowed), with `fcx:dateCalendar fcx:julianCalendar`. Claims inherit the
  date through `fco:hasSource`; events and states carry none.
- **Inferences.** Conclusions are `fco:Assertion` nodes, not factoids, typed by HiCO with
  `rgo:claim-inference` and derived from their premises (`prov:wasDerivedFrom`).
  `fco:Interpretation` was removed in FCO 0.6.0.

### 1.3 The extraction guide and rule 1.4

The stack ships **no SHACL shapes**. Its extraction rules are prose, in
`src/guide/extraction.md`: what becomes a claim, case by case, with a case table for RG VI
02029. Section 1 separates three kinds of content: **stated** (an `fco:Factoid` from an
extraction run), **inferred** (an `fco:Assertion`, not a factoid) and **added** (domain
knowledge, never a factoid, and visibly marked as added). **Rule 1.4** (this commit) adds a
fourth: a statement true only in a **possible world** under assumed conditions, such as that
Zadelman actually held the treasurership of St Gangolf (RG III 01482). It must be
distinguishable from an inference, with explicit conditions. Its encoding is open
(`docs/idea.md`, "Possible worlds", not implemented); RG III 01482 keeps it as an inference.

Bearing on DMW:

- **Q-113 (instance data, decided (b)).** The extraction Workflow should emit only *stated*
  content as factoids (rules 1.1, 2.2, 4.1). Inferences belong to a later Workflow, which
  matches Q-118's decision that interpretation is a separate layer. Possible-world
  statements are not extracted at all until Daniel encodes them. The rules become RG
  modelling conventions and review criteria (OM-CS-4), and some become shapes (rule 4.1:
  every person through a participation).
- **Q-118 (stable IRIs, decided (b)).** Q-118 names `owl:sameAs` as one way a later
  resolution step could join IRIs. FCO deliberately avoids that: identity is an
  `fco:EntityIdentificationAssertion` with a status, so a split (scenario S9) stays
  reversible. The later layer should use FCO's identity layer.

### 1.4 The worked regests

| File | What it encodes | Size and patterns |
|---|---|---|
| `rgi_instances.ttl` | The platform evaluators' mockup: nine scenarios S1–S9 (baseline vita, multi-span anchoring, conflict and adjudication, corroboration, identification, dates, edition layer, competing provisions, identity split). Real: RG IX 00109, RG IV 06680. **Synthetic:** RG IX 01234 and 04321, all external identifiers. Also the shared layer the other two load: the RG as `fabio:Work`, its volumes, RG Online, the agents, the module-version entities | 1,217 triples; 11 factoids, 10 attestations, 9 evidence sets, 5 identifications, 4 runs, 2 adjudications |
| `rgi_RG_III_01482.ttl` | **Johannes Zadelman, the whole vita** (2 regests): a provision with a non-obstance clause over four held benefices and a lawsuit, a vacancy by death, a dispensation; an annate payment of 30 fl. Two conclusions as inferences. Benefices, institutions and places identified; persons not | 1,780 triples; 9 factoids, 22 attestations, 22 evidence sets, 18 identifications, 2 inferences; the clause read as one reading (rule 4.4) |
| `rgi_RG_VI_02029.ttl` | **Henricus Schulteti and Johannes Pfluger, one regest**: provision of Pfluger to the parish church of Womszheim (8 m. arg.), vacancies by death and by resignation, a lawsuit, three ordinations, two abbreviator titles | 1,034 triples; 10 factoids, 11 attestations, 8 evidence sets, 4 identifications |

Shared patterns: one factoid per claim, anchored character-exactly to its fragment
(`oa:TextQuoteSelector` refined by `oa:TextPositionSelector`, 0-based over the fragment's
`c4o:hasContent`); `fco:hasSource` and `prov:wasDerivedFrom` on every claim;
`fco:usesEntityEvidenceSet` from claims to the entities they use; `fco:hasCoherenceContext`
materialised on mentions and attestations; one `fcx:ExtractionRun` per regest; every output
`fcx:candidate`: "encoded by an LLM, not yet reviewed".

**Against DMW's corpus** (RG_data, local clone at `9151318`): RG III 01482's head and both
regests equal RG_data's text exactly. RG VI 02029 does not: RG_data's vita has **eight**
regests, and Daniel's is the eighth. RG_data puts "et Johannes Pfluger presb. Spiren. dioc.
litt. ap. abbrev.:" at the start of that regest; Daniel reads it into the head, and his
spacing differs.

### 1.5 Load and check results

- **Parsing.** All six modules and three regest files parse with rdflib and pyoxigraph.
  (The mockup README still says no parser has run.)
- **DMW's check engine, OWL 2 RL.** The six modules: consistent, no unsatisfiable class
  (1,893 asserted, 1,943 inferred triples). With the three regest files: consistent, no
  unsatisfiable class (5,913 asserted, 8,033 inferred).
- **Undefined terms.** None: every `fco:`, `fcx:` and `rgo:` term the regests use is declared.
- **Issues** (OMF-1 to OMF-8 in section 6): `fco:hasSource` is used on 48 mentions although
  its domain is `fco:Factoid`; `owl:imports <https://hisqu.de/fco#>` names an IRI that is not
  the ontology's; `rdfs:isDefinedBy` is `fco#` and `fcx#` with a hash but `rgo` without;
  three RGO files have no ontology header; `fcx:sourceMarkedUncertain` is used once on a
  clause reading, which is not an `fco:Assertion`.

## 2. What in DMW's RG project depends on the old core

The RG seed declares **56 old-core terms** in six module items: 33 carried from `core2duo`
`d9cb1be` and 23 added by the campaign (21 classes, `rg:hasDatingEvidence`,
`rg:stringInRG`; campaign.md counts 19 classes). Its items use **three more that nothing
declares**: `rg:hasVitaPart` (named as a parent in the bibliography module), `rg:stringInRGX`
(term properties) and `rg:hasDate` (the RG 1 377 example). So 59 terms in all.

The "Moves how" column is the original plan; [phase 3](ontology-move-phase-3.md) replaces
it (2026-10-21).

| Item (kind) | Old-core use | Moves how |
|---|---|---|
| 6 ontology modules: "RG core: assertions, actors, places, sources" (12 terms, `rg-derived/`), "… events, states, participations, roles" (27, `rg-derived/`), "… register structure and sources" (9), "… persons, groups, institutions" (5), "… factoids and interpretations" (2), "… dioceses" (1) | declare all 56 | replaced (OM-CS-1, -3, -7); in phase 3, removed (P3-CS-3) |
| Label list "RG core labels (v1)" | 30 labels, one old-core class each (9 from v1, 21 from the campaign) | `ontology_terms` repointed, keys kept (OM-CS-4) |
| Annotation guideline | 30 terms, rendered from labels and ontology | rebuilt by its Workflow (OM-CS-4) |
| Term properties | `trigger`: `rg:stringInRG`, `rg:stringInRGX` | new version (OM-CS-4, OMQ-5) |
| Modelling conventions for the RG | 25 refs; the `rg:`/`rgd:` namespace table, entry structure, the `hasDate` note | rewritten for FCO and RGO (OM-CS-4) |
| Shapes "RG core shapes" | 13 node shapes over 29 terms, `owl_2_rl` | new shapes item (OM-CS-5), old removed (OM-CS-7) |
| 6 competency questions | SPARQL over `rg:`; 4 use `rg:hasDatingEvidence`; expected results on the starter examples | rewritten with the examples (OM-CS-6) |
| 5 few-shot examples | 42 to 130 old-core refs each; roles are ad hoc `rgd:` individuals (at least 13 names, e.g. both `adversary` and `opponent`, `deceased` and `deceased-person`); no span anchors, no status | realigned (OM-CS-6) |
| Starter examples: modelling | pins the 4 examples and the model version each assumed | new version (OM-CS-6) |
| History (`rg-derived/history`, 28 change sets) and 7 saved runs (9 change sets: 6 merged, 3 scrapped) | 2,031 and up to 2,076 refs; 16 draft names that exist only there (e.g. `RenewedProvisionMatter`, `DeceasedState`) | kept unchanged (4.4) |

**Unaffected:** RG bindings (item IDs only), corpus description, abbreviation table,
capability overrides, the four reviewed annotation sets (they name label keys, which stay),
reference vocabularies and the historians' taxonomy (its own namespace).

**The library seed is unaffected:** no old-core reference. "DMW term alignment shapes"
(AL-1 to AL-5), `match_term_candidates`, the prompts and steps read terms by role.

**Outside the seed:** `server/src/dmw/data/knowledge/graphs/provenance-mapping.toml`
(`dmw-provenance@1`: the core's identity and `rg:Assertion`, `rg:hasSource`,
`rg:Fragment`; K-3), its test `tests/data/knowledge/test_provenance_graphs.py`, a docstring
example in `content/process/term_properties.py`, and the docs: carry-over CO-7 to CO-11,
[knowledge-data.md K-3](../../components/knowledge-data.md#k-3--graphs-web-annotation-the-core-ontology-and-prov-o),
[checks.md TA-1](../../components/checks.md#term-alignment-against-reference-vocabularies-ta)
("later Daniel's FCO" as a reference vocabulary; it becomes the model instead), this
folder's README and `server/seed/rg/README.md`.

**Note on checks.** The check builder loads every few-shot example as the data graph
(`content/project/check_requests.py`). So shapes, questions and examples are one unit: if
the shapes moved first, the old examples would simply no longer be targeted and pass
silently. The order in 4.3 avoids that.

## 3. The term mapping

### 3.1 Coverage

| | exactMatch | closeMatch | broadMatch | narrowMatch | no match | total |
|---|---:|---:|---:|---:|---:|---:|
| From `core2duo` | 28 | 4 | 1 | 0 | 0 | 33 |
| Added by the campaign | 3 | 1 | 5 | 1 | 13 | 23 |
| Used, not declared | 1 | 1 | 0 | 0 | 1 | 3 |
| **All** | **32** | **6** | **6** | **1** | **14** | **59** |

19 rows need a decision (column `decision_needed` in the CSV). Relations read as SKOS from
the DMW term: `broadMatch` means the FCO/RGO term is broader.

**Term alignment dry run.** DMW's own AL-1 and AL-3 rules ("DMW term alignment shapes"),
with Daniel's stack as the bound reference and `skos:altLabel` as its trigger property:
AL-1 flags 55, every declared class and property (none has a mapping yet; AL does not target
the annotation property `rg:stringInRG`); **AL-3 finds four trigger
collisions**: `rg:Dispensation`/`rgo:DispensationEvent` (`disp.`),
`rg:ExpectativeEntitlement`/`rgo:BeneficeExpectancyState` (`gr. expect.`),
`rg:Litigation`/`rgo:LitigationEvent` (`litig.`) and `rg:Vacancy`/`rgo:VacancyEvent`
(`vac.`). Each is mapped below.

### 3.2 The core (33 terms, from `core2duo`)

| `rg:` term | Relation | Target | Note |
|---|---|---|---|
| `Actor`, `Place`, `Person`, `Group`, `Institution` | exact | `fco:` same name | same CIDOC-based definitions |
| `Assertion` | exact | `fco:Assertion` | FCO adds parent `prov:Entity`. In `dmw-provenance@1` |
| `Fragment` | exact | `fco:Fragment` | generalised to any source; parent `fabio:Excerpt`. In `dmw-provenance@1` |
| `Event`, `State`, `Participation`, `ActorRole` | exact | `fco:` same name | |
| `asserts`, `assertsEvent`, `assertsState`, `participatingActor`, `inRole` | exact | `fco:` same name | |
| `hasParticipation` | exact | `fco:hasParticipation` | domain dropped (events and states) |
| `hasAssertion` | close | `fco:hasAssertion` | domain widened to `fco:Fragment`, range narrowed to `fco:Factoid` |
| `hasSource` | close | `fco:hasSource` | domain narrowed to `fco:Factoid`; parent `prov:wasDerivedFrom`. In `dmw-provenance@1` (OMQ-2) |
| `preferredNameForThePerson`, `variantNameForThePerson` | exact | `fco:` same name | DMW's copy declared object properties with range `xsd:string`; FCO fixes this. Source forms go to `fco:surfaceForm` on mentions |
| `CurialUnitOfTransmission`, `PetitionerVita`, `PetitionerVitaHead`, `RGStructuralElement`, `Regesta`, `Diocesis` | exact | `rgo:` same name | namespace change; `PetitionerVita` is also an `fco:CoherenceContext` |
| `hasRGStructuralElement`, `hasRegesta`, `hasVitaHead` | exact | `rgo:` same name | |
| `hasLocationInArchive` | close | `rgo:hasLocationInArchive` | domain now `rgo:RGStructuralElement` |
| `Factoid` | close | `fco:Factoid` | corpus-independent, an `fco:ExtractedContent`; `fco:EntityAttestation` is a subclass |
| `Interpretation` | broad | `fco:Assertion` | `fco:Interpretation` removed in 0.6.0; inferences are assertions with a HiCO type |

### 3.3 The campaign's terms (23)

| `rg:` term | Relation | Target | Evidence, and the fate proposed |
|---|---|---|---|
| `BeneficeHolding` | exact | `rgo:BeneficeHoldingState` | both possession actually held (ius in re). **Replace** |
| `Dispensation` | exact | `rgo:DispensationEvent` | same definition, same `disp.` (AL-3). **Replace** |
| `Litigation` | exact | `rgo:LitigationEvent` | same, `litig.` (AL-3); RGO adds `rgo:litigant`, `rgo:hasLitigationSubject`. **Replace** |
| `ExpectativeEntitlement` | broad | `rgo:BeneficeExpectancyState` | RGO's also covers reservations; `gr. expect.` (AL-3). **Replace** |
| `ProvisionSiNeutri` | broad | `rgo:ProvisionEvent` | RGO's definition names "de prov. si neutri" as a provision formula. **Replace** unless a question needs the subclass (OMQ-7) |
| `RenewedProvision` | broad | `rgo:ProvisionEvent` | RGO names "de nova prov.". As above |
| `ProvisionMandate` | broad? | `rgo:ProvisionEvent` | **unclear**: RGO's formulas do not include `m. prov.` (OMQ-7) |
| `Vacancy` | close | `rgo:VacancyEvent` | same matter, different kind: a State (no incumbent) against RGO's Event (becoming vacant); `vac.` (AL-3) (OMQ-7) |
| `ProspectiveVacancy` | broad | `rgo:VacancyEvent` | RGO's vacancy reasons cover "will become vacant" (`vacat.`) (OMQ-7) |
| `Petition` | none | role `rgo:petitioner` | RGO models petitioning as a role on the grant, not an event (OMQ-7) |
| `Death` | none | `rgo:vacancy-by-death` | RGO deliberately does not model the death as an event: "the RG mentions it only as the ground of the vacancy" (OMQ-7) |
| `Resignation` | none | `rgo:vacancy-by-resignation` | a vacancy reason only; what a resignation gives up is open (rule 2.7) (OMQ-7) |
| `Concession` | narrow | `rgo:ProvisionEvent`, `…DispensationEvent`, `…IndulgenceEvent` | RGO has specific grants but no general one; Daniel's caveats list "How should a grant be modeled?" as open. **Extension** (OMQ-3) |
| `AcademicQualification` | none | | RGO's pattern would be a state plus a value vocabulary, like `rgo:OrdinationState`. **Extension** |
| `BeneficeAcceptance` | none | | **Extension** |
| `BeneficeIncompatibility` | none | | appears only inside `rgo:DispensationEvent`'s definition. **Extension** |
| `BirthImpediment`, `DeceasedStatus`, `LetterExpedition`, `NobleOrigin` | none | | **Extension** |
| `UnlawfulBeneficeHolding` | none | | RGO's holding is ius in re, which an intruder lacks, so not its subclass. **Extension**, to check with Daniel |
| `hasDatingEvidence` | none | (`fcx:statedDate`) | claim → quoted date fragment, against FCX's EDTF date on the regest (OMQ-6) |
| `stringInRG` | none | (`skos:altLabel@la`) | RGO's register forms (OMQ-5) |

Not in the seed but open on the campaign stack: `BullReading` and `GraceExtension`
(change sets `01a15a07…`, `01a15a65…`). RGO 0.5.0 has neither; they join the extension
candidates if Johannes accepts them.

**Fate in short.** 3 campaign classes are replaced by RGO's equivalent and 3 by RGO's broader
class; 6 meet a deliberate RGO choice and need a decision (OMQ-7); 9 have no counterpart and
would form an RG extension on top of RGO (OMQ-3, OMQ-4), offered to Daniel upstream. Since
2026-10-21 none is carried over: the build-out Workflow proposes what the entries need
fresh into `rgx:` ([phase 3](ontology-move-phase-3.md)).

**Undeclared terms (3):** `hasVitaPart` → `rgo:hasRGStructuralElement` (exact; labelled "has
vita part" in both); `hasDate` → `fcx:statedDate` (close; the v1 placeholder on RG 1 377);
`stringInRGX` → no match, as `stringInRG`.

## 4. The migration plan (superseded 2026-10-21)

**Superseded by [phase 3](ontology-move-phase-3.md) on 2026-10-21 and kept as history.**
Johannes dropped the bridge (OM-CS-2) and the carry-over of the campaign classes (OM-CS-3);
the old core leaves through P3-CS-1 to P3-CS-3 instead of OM-CS-7. What phase 2 built on
this plan is in [ontology-move-phase-2.md](ontology-move-phase-2.md).

### 4.1 Principles

Everything moves **inside DMW as reviewed change sets**, proposed by the process engineer in
RG Threads and merged by the curator, as in the campaign. Seed files change only by
`dmw-seed-export --with-history` from the stack where the change sets merged. Daniel's files
enter **unchanged**, so a repin is a diff of his files, and the pin is recorded per module.
Each change set leaves `main` with all checks honest: no item is ever left untargeted by the
shapes meant for it. Label keys stay, so the four reviewed annotation sets stay valid; every
item change is a new version of the same item ID, so bindings and pins keep resolving.

### 4.2 Prerequisites (DMW code and library, before the RG change sets)

| ID | What | Why | Effort |
|---|---|---|---|
| OM-P-1 | `dmw-provenance@2`: a new shipped mapping onto FCO terms (OMQ-2); dataset versions keep `@1` (K-3) | the three `rg:` terms leave the model | 0.5 d |
| OM-P-2 | **Pinned upstream modules**: a module item records its source (repository, commit, path, SHA-256); the change context (TA-2) leaves those terms out of `dmwt:NewTerm` (OMQ-8) | dry run: importing the stack as-is gives **121 AL-1, 23 AL-2 and 15 AL-3 violations** against the historians' taxonomy, all of them blocking | 1–1.5 d |
| OM-P-3 | Library Workflow **"Import pinned ontology modules"** (tool, step, Workflow), authored in the app like "Update the corpus from document records": reads the files from the opted-in workspace at a named commit, checks their digests, proposes one module item per file with its pin | D-8: `owl:imports` is not followed, so a module must be added as an item; the same Workflow does every repin | 1.5 d |

### 4.3 Change sets in the RG project, in order

```mermaid
flowchart LR
  P[OM-P-1..3] --> C1[CS-1 import stack] --> C2[CS-2 bridge] --> C3[CS-3 RG extension]
  C3 --> C4[CS-4 labels, triggers, conventions, guideline]
  C4 --> C5[CS-5 new shapes + Daniel's regests] --> C6[CS-6 realign examples + CQs]
  C6 --> C7[CS-7 retire old core] -. at the tag .-> C8[CS-8 repin]
```

| Change set | Content | Gate (must pass to merge) | Effort |
|---|---|---|---|
| **OM-CS-1** Import the stack | 6 module items from `d084bada`, unchanged, through OM-P-3: "FCO 0.7.0", "FCX 0.1.4", "RGO 0.5.0: core", "RGO: register structure", "RGO: events and states", "RGO: geography". The old modules stay | consistency and unsatisfiable classes over old and new together; no AL findings on pinned terms (OM-P-2); the triple diff (D-12) reviewed | 0.5 d |
| **OM-CS-2** Bridge (**dropped 2026-10-21**, removed by P3-CS-1) | One module "Old RG core 0.1.0 to FCO and RGO": each of the 59 terms with its SKOS relation, `owl:deprecated true` and `dcterms:isReplacedBy` where one target fits; `owl:equivalentClass`/`equivalentProperty` for the 32 exact matches only (OMQ-11) | consistency with the equivalences; no new class or property, so no AL findings | 0.5 d |
| **OM-CS-3** RG extension (**replaced 2026-10-21** by the build-out runs, P3-CS-5) | The kept campaign classes (OMQ-3), re-proposed through "Propose the model change" with RGO as the base: parents in FCO/RGO, the chosen namespace (OMQ-4), each with TA-3 alignment to the taxonomy and RGO, triggers with `attestedIn` | AL-1 to AL-5 as for any proposal; the campaign audit checklist (two entries each); consistency | 1.5 d |
| **OM-CS-4** Labels, triggers, conventions, guideline | Term properties: `trigger` → `skos:altLabel` (OMQ-5). Label list: the 30 labels' `ontology_terms` repointed per section 3, keys kept. Modelling conventions rewritten: namespaces, entry structure after RGO, the four entity layers, participations (rules 4.1–4.3), stated dates, statuses, and the extraction guide's rules 1.1–1.4 and 2.x as conventions. Then a run of "Build the annotation guideline" proposes the new guideline | process shapes; the curator checks each label's term against section 3; the guideline Workflow's run saved | 1 d |
| **OM-CS-5** New shapes and reference examples | Shapes "RG shapes on FCO and RGO" beside the old item: the 13 shapes moved, and fixed where Daniel's patterns differ (below); new ones for `fcx:hasStatus`, `fcx:statedDate` on regesta, span anchors. Daniel's two real regests as few-shot examples tagged `reference` (4.5), and an artifact "Reference examples (Daniel Motz, `d084bada`)" pinning them with the ontology version | the new shapes give no violation on the reference examples; each shape has a recorded failing case, as in the campaign | 1.5 d |
| **OM-CS-6** Realign the campaign examples | The 4 starter examples realigned (4.6) and RG 1 377 realigned or retired (it uses `rg:hasDate`; audit A6); the 6 questions rewritten (4 move from `hasDatingEvidence` to the `fcx:statedDate` path, the petition question to `rgo:petitioner`), expected results recomputed; a new "Starter examples: modelling" version; a guard question "Is any individual typed with a deprecated old-core term?" (expected: no) | new shapes: no violations on any example; all questions, the guard included, give their expected results | 2.5 d |
| **OM-CS-7** Retire the old core (**replaced 2026-10-21** by P3-CS-3, without a bridge) | Remove the 6 old modules and "RG core shapes". The bridge stays | consistency; `find_term_usage` finds `rg:` only in the bridge; all checks as in OM-CS-6 | 0.5 d |
| **OM-CS-8** Repin (ran 2026-10-27 to `core@946e76d4` before a tag, at Johannes's request; RG history `05-6d053baf9bca.json`) | When Daniel tags: OM-P-3 against the tag, the triple diff reviewed, dependents updated in the same change set where terms changed; kept current with the "Update change set" Workflow (audit D-4) while open | as OM-CS-1, plus all checks of OM-CS-6 | 0.5–1 d each |

**Shape changes the dry run asks for.** DMW's engine ran the 13 shapes, with old IRIs replaced
by the mapping, on Daniel's three files (`owl_2_rl`): 3 violations and 179 warnings. The 3
violations are the ordination participations of RG VI 02029, which have no `fco:inRole`
(rule 4.3; Daniel proposes `rgo:statusHolder`). Of the warnings, 97 are "asserts an event
or state", mostly on nodes that are factoids only by subclass or by domain: 43 entity
attestations and 48 mentions (OMF-1); 68 are "has a source" on evidence sets (39),
identifications (27) and inferences (2), which by design have none; 14 are "preferred name"
on the 14 per-vita proxy persons, whose names are on their mentions. So: `FactoidShape`
targets factoids that are not attestations; the source rule targets factoids only; the name
rule targets canonical persons; the role rule waits for OMQ-7's answer on `statusHolder`.

### 4.4 Historical saved runs

**Keep all seven saved runs and the history as they are.** They name exact item versions,
which stay reachable because the history is replayed before the items. Rewriting them
would falsify what the campaign did. The seed loader replays a saved run's change sets by
title and skips those the history already holds; after the move,
`dmw-seed-export --with-history` puts the migration change sets into the history too. Phase
2 must check this on a fresh server (see 4.7), because a merged saved-run change set that
is *not* in the history is replayed with `replace` on top of the items. Phase 1 suspected
this of run 01. **Checked in phase 2 (2026-10-20): it does not happen.** The loader matches
by replay title, not by recorded ID, and the history holds run 01's change set as "Annotation
guideline … (saved run 01a15818-…)". A fresh `just seed-rg` on an empty MongoDB replayed 0
change sets for run 01 (only the three scrapped proposals of runs 04 to 06), and the
guideline at `main` is the rebuilt one (29,420 bytes). `tests/seed/test_rg_seed.py` now
asserts that every merged saved-run change set is in the history by its replay title.

**Rerun a subset after the move**, as new saved runs: the guideline run (part of OM-CS-4);
one modelling run on an entry outside the starter set (RG 6 10605564, the similarity run, so
the comparison with the old ontology is direct); and the extraction run on RG 8 10801796, the
first evidence for Q-113 against FCO. About 1 d.

### 4.5 Daniel's regests as reference starter examples

- **Which:** the two real regests, RG III 01482 (entry `10301482`) and RG VI 02029
  (`10602029`). Not `rgi_instances.ttl`: its scenarios are for platform evaluation and
  partly synthetic (invented vitae and external identifiers); only the shared nodes the
  two regests need (the RG work, volumes III and VI, the agents, module versions) are copied
  into each example.
- **Form:** a few-shot example per regest: `input_text` and `source` from DMW's corpus
  document, `output_turtle` Daniel's encoding with the selectors re-anchored to DMW's
  segments (OMQ-9). RG III 01482 matches RG_data exactly, so this is offsets only. RG VI
  02029 needs the head/regest decision of section 1.4.
- **Role:** tag `reference`, not `modelling`. AUD-58 splits expert-built examples
  (evaluation) from agent-built ones (few-shot). Daniel's are expert-directed but
  `fcx:candidate`, LLM-encoded and unreviewed, so they become evaluation references only
  after Daniel reviews them (OMQ-9).
- **Pinned:** the "Reference examples" artifact names each example version, the content
  version of the model they conform to, and the upstream commit `d084bada`. A repin
  (OM-CS-8) updates them through review, or marks them as tied to the old version.
- **A full vita:** RG III 01482 is already a complete vita (2 of 2 regests). For a larger
  one, OMQ-10 proposes completing RG VI 02029 (8 regests in RG_data).

### 4.6 Realigning the four campaign examples

For 10300058, 10500240, 10700441 and 10905046, after Daniel's patterns:

1. Structure: `rgo:PetitionerVita`, head, regesta, `rgo:hasLocationInArchive`; the stated
   date as `fcx:statedDate` on each regest instead of a dating fragment.
2. Entities: a mention per span with selectors over DMW's segment text, an attestation per
   fragment, an evidence set per vita; no identifications (Q-118: a later layer).
3. Claims: one factoid per claim, its event or state typed with RGO (or the extension),
   people only through participations; roles from RGO (`rgo:petitioner`, `rgo:litigant`) or
   the benefice as role, as Daniel does, instead of the ad hoc `rgd:` roles. The grantee
   of a provision takes part in the role of the benefice.
4. Vacancies, deaths and resignations as OMQ-7 decides; in RGO's form, a
   `rgo:VacancyEvent` with `rgo:hasVacancyReason`, acknowledged by the provision.
5. Each claim `fcx:candidate`, generated by the example's extraction run; the curator's
   merge is the validation, recorded in the run's provenance, not as edited statuses.
6. What the text does not state stays out (rules 1.1–1.4). The campaign examples already
   follow this ("Execution and installation are not asserted").

The process engineer does this through the modelling Workflow with Daniel's two examples as
the selected few-shot examples, which also tests whether the agent learns the pattern.

### 4.7 Effect on `just seed-rg` and the export

- `just seed-rg` and `seed.json` stay the same. Loading order stays: history, items, library
  pin, saved runs.
- `rg-derived/items/ontology-modules/`: Daniel's 6 files, the bridge and the extension
  replace the 6 old files. (Superseded: since phase 3 only Daniel's 6 files, and the
  extension once reviewed; no bridge.) Daniel's files go to `rg-derived/`, because FCO and RGO quote
  short RG phrases ("presb. Spiren. dioc.", "Anna ux."), the rule the guideline follows.
  `provenance.json` gains one entry per upstream file: repository, commit, path, licence
  (CC BY 4.0), SHA-256.
- The history file grows by the migration change sets; the new saved runs join
  `rg-derived/saved-runs/` as 09 onwards; the old ones do not change.
- **Acceptance test for phase 2:** `just seed-rg` on a fresh server, then every item at
  `main` equals the exported item byte for byte, no old saved run merges anything (their
  merged change sets are found in the history; the 3 scrapped ones are scrapped again), and
  all checks give the results recorded at merge.
- Docs in the same commit: CO-7 (the pin becomes `d084bada`, FCO/FCX/RGO, "to be replaced"
  at Daniel's tag), CO-8 and CO-11, K-3, TA-1, `server/seed/rg/README.md` and this folder's
  README.

### 4.8 Effort

| Part | Agent-days |
|---|---|
| Prerequisites OM-P-1 to OM-P-3 | 3–3.5 |
| OM-CS-1 to OM-CS-7 | 8 |
| Reruns, export, acceptance test, docs | 2 |
| **Total** | **13–13.5**, plus Johannes's and Daniel's review |

Optional afterwards: the full vita of RG VI 02029 as a reference example, 1.5–2 d; each
repin, 0.5–1 d. The campaign's review rounds (tools sent back twice, examples once) are
included.

### 4.9 Risks

- **The branch moves before the tag.** `d084bada` is 8 commits ahead of `core` and 8
  behind (FCO 0.6.0 and RGO 0.3.0 on `core`, 2026-10-16). Daniel's merge may change terms
  the RG items now use. OM-CS-8 absorbs it; earlier versions stay readable in the history.
- **Unreviewed reference data.** Daniel's encodings are candidates. Using them as
  evaluation gold before his review would grade agents against unreviewed answers.
- **Kind conflicts** (OMQ-7) change the examples' shape; deciding them late redoes OM-CS-6.

## 5. Questions for Johannes (and Daniel)

Answers go to `docs/open-questions.md` when reviewed.

**Answers.** Phase 2 ran on the orchestrator's provisional answers of 2026-10-20. On
2026-10-21 Johannes replaced three of them and set the base
([statement](../../sources/johannes-intent-2026-10-21.md)); phase 3 runs on these. The
others stay provisional, awaiting Johannes, each built only as far as the move needs.

| Question | Answer | Status |
|---|---|---|
| Base | Build strictly on FCO 0.7.0 and RGO 0.5.0 (with FCX 0.1.4) at `d084bada` for now. Deviations stay open proposals in DMW for review; none merges this round. Since 2026-10-27: FCO 0.8.0, FCX 0.3.0 and RGO 0.6.0 at `core@946e76d4` (OM-CS-8) | Johannes, 2026-10-21; repin Johannes, 2026-10-27 |
| OMQ-1 | (a): merge pinned to `d084bada`; repin later (OM-CS-8) | provisional |
| OMQ-2 | The FCO provenance mapping is RG project data, not a platform default. Its terms: (c) since FCO 0.8.0 widened `fco:hasSource` (`dmw-provenance@3`) | Johannes, 2026-10-21 (replaces (b)); terms (c) provisional, 2026-10-27 |
| OMQ-3 | No carry-over. The build-out Workflow runs on the entries that motivated the campaign classes, on Daniel's base, and proposes what they need fresh into `rgx:`. Saved run 09 is input for that review, not its result | Johannes, 2026-10-21 (replaces (a)) |
| OMQ-4 | (b): staging namespace `https://w3id.org/hisqu/rg-extension#` (prefix `rgx:`), owned by the RG project's curators; a term Daniel adopts is deprecated with `dcterms:isReplacedBy`. Local only: the w3id redirect is not published | provisional |
| OMQ-5 | (a): `skos:altLabel` as the trigger role | provisional |
| OMQ-6 | (a): FCX's stated date; since FCX 0.3.0, as a date record (`fcx:dateRecord`, rule 2.9), because `fcx:statedDate` is for Gregorian-compatible dates only | provisional; follows FCX 0.3.0 |
| OMQ-7 | (c): follow RGO by default; deviate only with a competency question as the reason, as an open `rgx:` proposal | stays (c); deviations open (Base) |
| OMQ-8 | (a) now: pinned upstream modules are exempt from AL; their alignment is a later Workflow run | provisional |
| OMQ-9 | (a): Daniel's regests re-anchored onto DMW's documents, marked as reference examples pending his review; the RG VI 02029 head question goes to Daniel | provisional |
| OMQ-10 | (a): completing RG VI 02029 as the full vita is a content task for a later Workflow run; prepared, not hand-written | provisional |
| OMQ-11 | No bridge module. The old `rg:` terms leave the model completely; old saved runs and dataset versions stay readable through the versions they name; the term mapping survives only as frozen reference data ([the CSV](ontology-move-mapping.csv)), never as ontology | Johannes, 2026-10-21 (replaces (a)) |
| OMQ-12 | (a): Johannes passes the findings to Daniel. DMW does not contact upstream | provisional |

The options below are the questions as asked on 2026-10-20, kept as history; the table
above holds the current answers.

- **OMQ-1 · Merge now or hold for the tag?** The roadmap row says both "the move runs now,
  not after the release" and "merge it once Daniel merges into `core` and tags".
  (a) merge pinned to `d084bada`, repin later (OM-CS-8); (b) keep it a draft, refreshed
  until the tag. *Recommendation:* (a), as the row's bold decision of 2026-10-20 says.
- **OMQ-2 · Which FCO terms carry DMW's annotations (`dmw-provenance@2`)?** (a) rename
  1:1 to `fco:Assertion`, `fco:hasSource`, `fco:Fragment`: every annotation then becomes an
  inferred `fco:Factoid` through `fco:hasSource`'s domain; (b) `fco:ExtractedContent`
  (FCO's class for any interpretive artefact of a text, human or machine),
  `prov:wasDerivedFrom` (the parent of `fco:hasSource`) and `fco:Fragment`; (c) as (b), but
  with `fco:hasSource` once Daniel widens its domain (OMF-1). *Recommendation:* (b) now,
  (c) when Daniel agrees. **Decided 2026-10-21:** the mapping is RG project data, not a
  platform default (table above).
- **OMQ-3 · The 9 campaign classes RGO lacks** (`Concession` among them), and the open
  `BullReading` and `GraceExtension`: (a) re-propose them through the modelling Workflow
  into an RG extension on top of RGO, then offer them to Daniel; (b) carry them over re-parented,
  without re-proposal; (c) drop them until the historians ask. *Recommendation:* (a): the
  re-proposal records their alignment, which the campaign's terms predate. **Decided
  2026-10-21:** no carry-over; the build-out Workflow proposes what the entries need (table
  above).
- **OMQ-4 · Namespace of the RG extension.** (a) `rgo:`, minted by Daniel upstream (ID-1:
  only the owner mints); (b) a new sub-namespace, such as
  `https://w3id.org/hisqu/rg-extension#`, owned by the RG project's curators (ID-1 rule 1);
  (c) the old `https://hisqu.de/ontology#`, which Daniel retired. *Recommendation:* (b) as staging, (a) as the goal: a term Daniel
  adopts gets `owl:deprecated` and `dcterms:isReplacedBy` its `rgo:` term.
- **OMQ-5 · Trigger property.** (a) bind `skos:altLabel` as the trigger role, as RGO uses
  it (it also catches `rgo:petitioner`'s "Bittsteller" and "supplicant"); (b) keep
  `rg:stringInRG` in the extension; (c) ask Daniel for a register-form subproperty of
  `skos:altLabel`. *Recommendation:* (a) now, (c) upstream.
- **OMQ-6 · Dates.** Adopt FCX's stated date (EDTF literal on the regest, Julian calendar,
  inherited by claims) and drop `rg:hasDatingEvidence`? (a) yes; (b) keep both.
  *Recommendation:* (a); the dating text stays anchored as part of the regest.
- **OMQ-7 · Where RGO decided differently.** Vacancy as an event, not a state; petitioning as
  a role, not an event; death and resignation as vacancy reasons; "si neutri" and "nova"
  provisions as plain `rgo:ProvisionEvent`. (a) follow RGO; (b) keep the campaign's
  modelling in the extension; (c) follow RGO except where a competency question needs the
  distinction. Daniel to say whether `m. prov.` is a provision, whether an intruder's
  holding fits anywhere, and whether `rgo:statusHolder` comes. *Recommendation:* (c).
- **OMQ-8 · Daniel's terms and DMW's alignment gate.** (a) exempt pinned upstream modules
  from AL (OM-P-2); (b) first align all 121 terms to the historians' taxonomy in an RG-side
  module; (c) (a) now, and (b) later as an alignment Workflow run whose result is offered to
  Daniel. *Recommendation:* (c).
- **OMQ-9 · The reference examples.** (a) re-anchor onto DMW's documents, with Daniel's
  review before they serve as evaluation references; (b) take them with Daniel's own text,
  not linked to corpus documents. And for RG VI 02029: is "et Johannes Pfluger … abbrev.:"
  part of the head (Daniel) or of the eighth regest (RG_data)? *Recommendation:* (a); the
  head question to Daniel and the RG_data maintainers.
- **OMQ-10 · Which full petitioner's vita?** (a) complete RG VI 02029 (7 regests to add,
  with collations, provisions, a reservation, a bull reading `l. b.`, resignations and
  litigation); (b) Zadelman across volumes (RG II 05177, III 01482, IV 09926), which joins vitae and so needs
  the identity layer Q-118 puts later; (c) RG III 01482 as it is. *Recommendation:* (a).
- **OMQ-11 · Keep a bridge module?** (a) yes: the old terms stay in the model, deprecated
  and mapped, so `dmw-provenance@1` dataset versions and the history stay readable; (b) no,
  the mapping lives only in this folder's CSV. *Recommendation:* (a). **Decided 2026-10-21:
  (b), no bridge** (table above).
- **OMQ-12 · How DMW contributes upstream.** DMW reuses rather than forks. (a) Johannes
  passes section 6 and the extension candidates to Daniel; (b) DMW opens issues or pull
  requests on `HisQu/Ontology-Development`, each with Johannes's go-ahead.
  *Recommendation:* (a) for this round, then (b) for concrete fixes (OMF-2, OMF-3) once
  Daniel agrees.

## 6. Findings for Daniel

- **OMF-1** `fco:hasSource` has domain `fco:Factoid`, but the regests use it on 48 mentions
  (41 explicit, 7 coreferent). Under RDFS or OWL 2 RL those become factoids, against the
  mockup README's rule that mentions stay distinct from factoids. Widen the domain to
  `fco:ExtractedContent`, or use `prov:wasDerivedFrom` on mentions.
- **OMF-2** FCX and RGO import `<https://hisqu.de/fco#>`; the ontology IRI is
  `<https://hisqu.de/fco>`. `rdfs:isDefinedBy` is `…/fco#` and `…/fcx#` but `…/rgo`.
- **OMF-3** `rgo_bibliography.ttl`, `rgo_events.ttl` and `rgo_geo.ttl` have no ontology
  header; they rely on `catont.sh`. A tool that loads files one by one, as DMW does, sees
  RGO's version IRI only on `rgo_core.ttl`.
- **OMF-4** `rgo_core.ttl` imports Viewsari, which by his README's own "D-4" does not
  resolve publicly.
- **OMF-5** The mockup README is stale: "fco.ttl 0.4.0 draft", a `rgo_provenance.ttl` that
  does not exist, and "no Turtle parser … has been executed". DMW's run: all files parse;
  OWL 2 RL finds them consistent.
- **OMF-6** `fcx:sourceMarkedUncertain` (domain `fco:Assertion`) is used on
  `rgi:Reading_NonObstance_Provision_Zadelman`, a clause reading typed only `oa:Annotation`
  and `prov:Entity`. Clause readings (rule 4.4) have no FCO class yet.
- **OMF-7** The three ordination participations in RG VI 02029 have no role (rule 4.3);
  shapes that require a role report them. The proposed `rgo:statusHolder` would close it.
- **OMF-8** RG VI 02029: the head/regest split differs from RG_data (section 1.4).
- **OMF-9** `skos:altLabel` mixes register forms and modern synonyms; a register-form
  subproperty would let tools tell them apart (OMQ-5).
- **OMF-10** The extension proposals of the build-out runs (phase 3, P3-CS-5 and P3-CS-7),
  open for review; section 3.3's candidates are their input, not a carry-over.

**Status at `core@946e76d4` (OM-CS-8, 2026-10-27).** Resolved upstream: OMF-1 (`fco:hasSource`'s
domain is `fco:ExtractedContent`), OMF-2 (imports and `rdfs:isDefinedBy` name
`<https://hisqu.de/fco>` and `<https://hisqu.de/fcx>`), OMF-4 (the Viewsari import is gone),
OMF-5 (the mockup README no longer names `fco.ttl` 0.4.0 or `rgo_provenance.ttl`) and OMF-7
(rule 4.3: the order is the participation's role, `fco:inRole rgo:priest`). Still open: OMF-3
(three RGO files have no ontology header), OMF-6 (the clause reading in RG III 01482 still
carries `fcx:sourceMarkedUncertain`, domain `fco:Assertion`), OMF-8 and OMF-9 (not rechecked).
