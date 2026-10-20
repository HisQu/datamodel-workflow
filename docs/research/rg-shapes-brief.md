# RG shapes: evidence and candidate constraints

Research brief, 2026-10-20. **No shapes are enacted here.** The in-app agent should propose a shapes item as a change set; the curator reviews it and runs checks. Johannes's clarification governs this brief: use **core@d9cb1be6 and the recorded-facts provenance model**. The historians' taxonomy is reference material for intent and future term lookup. It is not imported, aligned by OWL axioms, or carried over.

`rg:` means `https://hisqu.de/ontology#`. `tax:` abbreviates `http://hisqu.de/rg_ontology/ontology/` **only in evidence citations**. Every candidate target, path and class below uses a core term. Correspondences below are research judgements, not `owl:equivalentClass` assertions.

## Sources and reproducibility

| ID | Source and revision | Use |
|---|---|---|
| S1 | `legacy/deps/Ontology-Development`, `origin/main` = `1390cd82eb4e954e34b34f54a93c7def9cd716aa`, `files/raw/rg_ontology.ttl` | Historians' definitions, editorial notes, examples and triggers. |
| S2 | Same repository, `core` and `core2duo` both = `d9cb1be622f8c9b17f4ab3dc5c88439f1d6e642d`; six `src/ontology/rgo_*.ttl` modules | Authoritative core vocabulary, version IRI `https://hisqu.de/ontology/0.1.0`. |
| S3 | S1 `files/processed/rg_ontology.ttl`, `rg_ontology_annotation_labels_core.ttl`, and `Kontrollen/Retrieval_TestPairs-RG_Gesamtontologie-2.yaml` | Processed views and ten historian test pairs; absent dates and implicit actors. |
| S4 | S2 `docs/rg1-377.ttl`, `docs/rg1-377_2.ttl` | Two worked alternatives for the **same** entry, `10100377`; not independent observations. |
| S5 | `legacy/pipelines/OPA` HEAD `6455aeda2cf1b3680ee261d261153c70e9481827`; `src/opa/create_prompt.py`, `tests/prompt_preview/20260317-134309-147816/{context_examples.json,system_prompt.md,stage2_instruction_prompt.md}`; also OPA-refactor's prompt builder | Reference/few-shot handling and deterministic instance IRI conventions. Snapshot is a test fixture, not production statistics. |
| S6 | `legacy/dmw/datamodel-workflow` HEAD `847dbd441a6069c07f92094bbb9c0ef95d6d9f77`; `src/datamodel_workflow/{ontology_contracts.py,ontology_merge_review.py,mock_ontology_generation.py}` and `debug_output/ontology_merged_1.16.0_10100377_1.16.0_d530349860c248c1a3ac333cfa73f1b5.ttl` | Separate TBox/ABox contract, parsing and mock/debug evidence; no server/database access. |
| S7 | `legacy/corpus/RG_data` HEAD `19056a11478d6e525db6c3792eae24f38991bb0f`, local `rg_json/rg1.json` through `rg10.json` | Public historical text; sample describes these local files. HEAD alone does not certify uncommitted file bytes. |
| S8 | v2 HEAD at inspection `d5c9155bc4eff3f57b760eadc9c53b798c0418a9`, local `docs/components/knowledge-data.md` K-1–K-5; `server/src/dmw/data/knowledge/graphs/provenance-mapping.toml`; `server/src/dmw/data/checks/{check_graphs.py,shapes.py}` | Graph boundaries, pinned mapping and actual check semantics. Concurrent working-tree changes exist; references describe inspected files. |
| S9 | Local `v2/server/seed/processes/items/artifacts/modelling-conventions.md` | Fictional conventions: preserve spelling, omit unstated facts, separate individuals. Its namespace, amount/currency/date paths and no-inference rule do not define RG's core. |

Branch content was read with `git -C <repo> show <ref>:<path>`; no checkout or legacy edits. `coreApplied` in both ontology repositories resolves to `0147610afa1aa88aba2f2d1293f38295a796650a`, **not** the pin. Its mockup is comparative evidence only.

Small reproducible scripts live in `.local/rg-shapes/`: `analyze.py` (inventory), `details.py` (declarations, processed views and pinned examples), `sample.py` (sample and trigger tests), `check_details.py` (inspect exceptions), `inventory.py` (bounded local TTL inventory). Run from workspace root with Python 3 and RDFLib; use `PYTHONIOENCODING=utf-8` on Windows. They print results and do not change legacy files. The core modules share Turtle prefix context: `rgo_core.ttl` uses `prov:` without declaring it locally. The analysis supplies that standard prefix in memory; it does not repair the pinned source. Imports are not fetched or counted.

## Counts and core-versus-taxonomy gaps

S1 has **649 named classes, 91 object properties, 22 datatype properties (113 together), and 8 annotation properties**, in 6,425 triples. It contains 666 `stringInRG` and 449 `stringInRGX` assertions. S3's processed `rg_ontology.ttl` has the same triple count and declarations; the annotation-labels-core view has 6,171 triples, 651 class declarations and 130 property declarations including annotations. Its filename does not make it the new core.

S2 has **19 named classes**, two anonymous class expressions, **14 object properties**, no declared datatype properties, and three external OBO annotation properties, in 342 triples before imports. Two object properties have literal `xsd:string` ranges (see risks). There are **zero identical class or property IRIs** between S1 and S2. An IRI count is not a semantic mapping count.

| Core class(es), all named classes covered | Taxonomy reference | What survives, and what is missing |
|---|---|---|
| `Person`, `Actor` | `tax:Person`, `tax:Akteur` | Actor/person distinction. Preferred/variant full-name paths replace the old name-part scheme. No direct office, institution or diocese path on Person. |
| `Group`, `Institution` | `tax:Institution`; actor/group descriptions | Core subclasses of Actor; no automatic equivalence to historical status/institution subtypes. Group/Institution are disjoint in core. |
| `Place`, `Diocesis` | `tax:Ort`, `tax:Dioezese` | Diocesis is a Place. No named relation connects an actor or role to a diocese. |
| `ActorRole` | `tax:Kirchliches_Amt`, `tax:Pfruende`, functions/occupations | Broad coverage of offices/benefices, not a distinct Benefice class or old property network. No value, vacancy, institution or location paths. |
| `Event`, `State`, `Participation` | `tax:Ereignis`, office/status descriptions | Reified contextual participation replaces direct actor attributes. State/Participation are new machinery without exact counterparts. No Provision subtype or benefice/recipient-specific path. |
| `Assertion`, `Factoid`, `Interpretation` | Event-to-source notes and `tax:Quellenbeleg` (contextual evidence only) | Explicit claim layer is new. An annotation Assertion need not be a Factoid or assert a historical event. No date property. |
| `Fragment` | Source/quotation intent, no exact counterpart | Citable unit, subclass of PROV Entity; DMW's OA targets. It is not the generation activity. |
| `RGStructuralElement`, `PetitionerVita`, `PetitionerVitaHead`, `Regesta` | `tax:RG-Strukturelement`, `tax:Petentenvita`, `tax:Kopf`, `tax:Regest` | Structural classes with new IRIs. Part-property hierarchy has a dangling hasVitaPart. No RG volume/entry-number properties. |
| `CurialUnitOfTransmission` | `tax:Kuriale_Ueberlieferungseinheit`, `tax:Fundstelle`, `tax:Quellenbeleg` | Broader source-reference concept, subclass of Fragment; not three equivalent classes. No formal folio/band/date decomposition. |

### Every declared core domain property

No property has a stated exact/minimum/maximum cardinality. The only existential requirements are on Participation: some `inRole` ActorRole and some `participatingActor` Actor, through an intersection of OWL restrictions.

| Property | Declared domain → range | Extra axiom / implication |
|---|---|---|
| `hasAssertion` | RGStructuralElement → Assertion | Do not narrow range to Factoid globally. |
| `asserts` | Assertion → owl:Thing | Core says use specialised properties; no useful sh:class owl:Thing check. |
| `assertsEvent` | Assertion → Event | Subproperty of asserts. |
| `assertsState` | Assertion → State | Subproperty of asserts. |
| `hasSource` | Assertion → Fragment | DMW mapping uses this inside the assertion graph. |
| `hasParticipation` | Event → Participation | State's prose also uses it; State then entails Event too. |
| `participatingActor` | Participation → Actor | Person, Group or Institution; do not force Person. |
| `inRole` | Participation → ActorRole | Contextual role, not global person attribute. |
| `hasRGStructuralElement` | PetitionerVita → RGStructuralElement | Declared structural property. |
| `hasVitaHead` | no domain → PetitionerVitaHead | Subproperty of undeclared hasVitaPart, not hasRGStructuralElement. |
| `hasRegesta` | no domain → Regesta | Same dangling superproperty. |
| `hasLocationInArchive` | union(RGStructuralElement, CurialUnitOfTransmission) → CurialUnitOfTransmission | Do not turn union into membership of both classes. |
| `preferredNameForThePerson` | Person → xsd:string | Declared ObjectProperty; examples use literals. |
| `variantNameForThePerson` | Person → xsd:string | Same mismatch; no cardinality. |

Three OBO annotation properties (`IAO_0000112`, `IAO_0000115`, `IAO_0000118`) carry examples, definitions and alternative labels. They are not extracted-data paths in the candidates.

### Property correspondences and missing relationships

These are conceptual comparisons, not executable property mappings. In particular a direct relation cannot be replaced by just one edge of the new participation chain.

| Core property or group | Closest S1 properties | Difference / gap |
|---|---|---|
| hasAssertion; asserts; assertsEvent; assertsState | tax:ist_zentrales_Ereignis_in, tax:ist_nachgeordnetes_Ereignis_in | Old event→structural-element relations become structural element→Assertion→Event/State. No exact counterpart for the new intermediary properties. Central/subordinate distinction has no core path. |
| hasParticipation; participatingActor; inRole | tax:hat_Beteiligten, tax:hat_Petenten, tax:hat_Gnadengewaehrer, tax:hat_Amt, tax:hat_Personenzuschreibung | New contextual participation replaces numerous direct links. It does not preserve each old relation's specific semantics without reviewed role terms. |
| hasSource | tax:hat_Quellenbeleg | Evidence intent survives; domain now Assertion, range Fragment. Not an automatic equivalent-property declaration. |
| hasLocationInArchive | tax:hat_Fundstelle, tax:hat_kuriale_Ueberlieferungseinheit, tax:ist_Teil_von_Ueberlieferungseinheit | New source/reference pattern is broader; old decomposed source fields are not encoded by one link. |
| hasRGStructuralElement; hasVitaHead; hasRegesta | Structural class definitions Q1–Q3 | No direct named counterpart among S1's declared properties. Core part relations are new, with the hierarchy defect noted above. |
| preferredNameForThePerson; variantNameForThePerson | tax:hat_Name, tax:hat_Vorname, tax:hat_Familienname, tax:hat_Vornamensvariante, tax:hat_Familiennamensvariante | Full preferred/variant forms, not name-part decomposition; no lossless automatic replacement. |
| No core path | tax:hat_Vakanzgrund, tax:hat_Pfruendenwert, tax:hat_Geldsumme, tax:hat_Betrag, tax:hat_Waehrung | Candidate extensions only. |
| No core path | tax:hat_Dioezesanzugehoerigkeit, tax:hat_Ort, tax:bezieht_sich_auf_kirchliche_Institution | Classes alone do not encode the location/institution relationship. |
| No core path | tax:bezieht_sich_auf_RG-Band, tax:hat_RG-ID, tax:hat_Bandnummer, tax:hat_Folioangabe, tax:hat_Datum | Entry/source identifiers and historical dating need reviewed vocabulary; existing DMW provenance identities remain separate. |

## Historian evidence anchors

Verbatim excerpts of S1 annotations; the `tax:` expansion above gives each full IRI. These are evidence of intent, not adopted constraints. S2 is direct authority where the new claim/participation machinery has no counterpart.

| Anchor | Class IRI / annotation | Quote and consequence for core |
|---|---|---|
| Q1 | `tax:Petentenvita`, skos:definition | “Sie besteht - bis auf Ausnahmen im RG 1 - aus einem Kopf und mindestens einem Regest.” → missing structural parts should initially warn. |
| Q2 | `tax:Kopf`, skos:definition | “Nur selten finden sich hier Ereignisse und wenn, dann nur nachgeordnete” → no mandatory event on every head. |
| Q3 | `tax:Regest`, skos:definition | “auch wenn sie keinen rechtsrelevanten Inhalte zusammenfassen.” → no forced event for cross-references. |
| Q4 | `tax:Ereignis`, skos:editorialNote | “Zu den Ereignissen gehört die Angabe des jeweiligen RG-Strukturelements (Kopf oder Regest), in dem es auftritt” → traceability through the new assertion layer. |
| Q5 | `tax:Person`, skos:editorialNote | “Wenn kein Name genannt ist, können auch Nomen, die eine Person bezeichnen, als „Person“ annotiert werden, etwa dux Austrie.” → preferred name is not universally required. The note also permits implicit pronouns and recommends “Information fehlt” for old name-part fields; that sentinel policy is not carried into core. |
| Q6 | `tax:Institution`, skos:editorialNote | “im RG können einzelne Glieder dieser Beziehungskette, insbesondere Amt oder Institution, jedoch fehlen.” → no complete person–office–institution–place chain requirement. |
| Q7 | `tax:Pfruende`, skos:editorialNote | “teilweise fehlen Kirchliche Institution und Ort” and “immer: Kirchliches Amt oder das Wort "beneficium"” → ActorRole coverage, without compulsory institution/location. |
| Q8 | `tax:Vakanzgrund`, skos:definition | “Ein Vakanzgrund ist der Grund, aus dem eine Pfründe frei geworden ist (vac.) oder frei werden wird (vacat.).” → vacancy/benefice relation needs a core extension. |
| Q9 | `tax:Geldsumme`, skos:definition | “Eine Geldsumme ist ein in einer Währung oder Rechnungseinheit angegebener Geldbetrag.” → amount/currency are extension evidence only. |
| Q10 | `tax:Kuriale_Ueberlieferungseinheit`, skos:editorialNote | “Andere selten zitierte Quellen werden mit Archiv- oder Bibliothekssignaturen zitiert, die ohne weiteres verständlich sind.” → no closed archival abbreviation whitelist. |
| Q11 | `tax:Quellenbeleg`, skos:definition | “Sie beinhalten die Angabe der Fundstelle und ein dazugehöriges Datum” → intended description, qualified by omissions and missing core date paths. |
| Q12 | `tax:Einfache_Provision`, skos:definition | “Eine einfache Provision ist eine kanonische Verleihung eines Kirchenamtes oder Benefiziums durch die zuständige kirchliche Autorität an eine bestimmte Person.” → future specialised pattern; not every Event is a provision. |
| Q13 | `tax:Ort`, skos:definition | “Ein Ort ist eine räumlich bestimmbare Einheit” → Place/Diocesis intent; no core location relation to constrain. |

## Fixed-seed source check

S7 volumes contain respectively **3,845; 10,076; 2,298; 15,046; 9,570; 6,012; 2,938; 5,984; 6,307; 9,994 = 72,070 entries**. `sample.py` uses one `random.Random(20261020)`, volumes 1–10 in order, `sample(sorted(entry_ids), 20)` per volume: **200 distinct entries**. This is volume-stratified, not corpus-proportional. Rates below describe the sample, not corpus prevalence.

Tests use header plus all subentry text, NFKC, lowercase, collapsed whitespace, escaped literal triggers and word-edge guards. Taxonomy trigger sets include descendants via rdfs:subClassOf. stringInRGX is another lexical form, not executed as regex. The benefice proxy supplements office triggers with `benef.`, `beneficium`, `beneficia`, `par. eccl.`, `vicar.`, `alt.`, `preb.` from Q7/examples. It is broad and does not establish a relation between a particular provision and benefice. `prov.` can mean province; event detection remains noisy.

Missing trigger means **unmatched**, not necessarily unmentioned. We did not generate RDF or measure SHACL conformance on these texts. Text matching cannot verify graph-level types, cardinalities or provenance. Each candidate distinguishes lexical/structural evidence, worked examples and application contracts.

| Evidence ID / test | Match / denominator; unmatched | Two positive IDs | Exceptions or negative IDs |
|---|---|---|---|
| E1 Non-empty header | 200/200; 0 | `10103172`, `10101884` | Header is not proof of a named individual. |
| E2 Non-empty subentry | 186/200; 14 | `10103172`, `10101884` | `11002622`, `11008877`: complete regest in header; all 14 are RG10. Do not invent subentries. |
| E3 Provision trigger | 54/200 | `10103053`, `10101286` | Benefice proxy 52/54; `10702843`, `10805336` are false negatives (`per. eccl.`, `capel.`). No true omission established by those misses. All 54 have a header; this does not verify the recipient. |
| E4 Vacancy trigger | 74/200 | `10101286`, `10100256` | Benefice proxy 71/74; misses include E3's two examples. Not evidence for three missing benefices. |
| E5 Currency trigger | 71/200 | `10201485`, `10302074` | Restricted numeric/currency regex 70/71. `10503909` has `24 l. T. p.`: detector miss. One amount-regex hit lacks a taxonomy currency hit; the overall regex count of 71 is coincidental. |
| E6 Office / diocese context | Office 139/200; diocese 167/200 | Office `10103172`, `10101884`; diocese `10101884`, `10103053` | No office hit `10102670`, `10103520`; no dioc. hit `10103172`, `10102670`. Whole-entry matches do not attach these to a person. |
| E7 Citation proxy | 188/200; among 186 with subentry, 175/186 | `10103172`, `10101884` | `10103520`: “v. Meynso de Weyborch.”; `10100269`: “v. Albertus Pekk.” Genuine cross-reference-only entries. Regex recognises uppercase S/L/V/A/I/K/Q/T/O followed by digits; other sources can be missed. |
| E8 Full day–month–year proxy | 172/200; among 186 with subentry, 159/186 | `10103053`, `10101286` | `10103172`, `10101884` have citations but no date in inspected text. `10805336` uses feb. rather than febr.: detector miss. Partial dates and s.d. not captured. |
| E9 Anonymous-name proxy | N. N. in header 0/200 | No positive sampled examples | S3 test pair RG 5/1 has N. N.; Q5 permits unnamed persons. Zero sample hits cannot justify strict names. |
| E10 Entry identity | 200/200 have file volume and JSON key | `10103172`, `10208943_AM_241` | Keys can have suffixes; no numeric-only identifier requirement. No core volume/number path. |

Per-volume provision/vacancy/currency matches: RG1 `2/3/0`; RG2 `8/5/1`; RG3 `3/3/1`; RG4 `2/7/0`; RG5 `9/11/13`; RG6 `3/6/7`; RG7 `7/13/16`; RG8 `9/9/9`; RG9 `6/12/12`; RG10 `5/5/12` (denominator 20 each). Sparse early-volume currency hits limit generalisation.

## What v1 actually demonstrates

The bounded local `rg --files --hidden legacy -g '*.ttl'` inventory excludes nested .local recovery copies, .git and virtual environments: **37 files, 34 independently parseable, 3 parse failures**. It is not a census of database-held generation outputs. Debug files contain inherited vocabulary individuals (dioceses, titular churches, universities); counting those as extracted instances gives a false popularity ranking. Nested recovery/benchmark copies encountered during discovery are excluded to avoid duplication.

The two pinned examples show alternatives for one source. The coreApplied mockup is synthetic and unpinned. Counts below are explicit rdf:type occurrences of shared core classes, not production frequencies.

| Core class | S4 example 1 | S4 example 2 | coreApplied mockup |
|---|---:|---:|---:|
| Participation | 4 | 4 | 0 |
| ActorRole | 2 | 3 | 0 |
| Factoid | 2 | 2 | 0 |
| Person | 2 | 2 | 0 |
| Event | 2 | 1 | 0 |
| State | 0 | 1 | 0 |
| Regesta | 1 | 1 | 7 |
| CurialUnitOfTransmission | 1 | 1 | 12 |
| PetitionerVita | 1 | 0 | 4 |
| PetitionerVitaHead | 1 | 0 | 4 |
| Place | 1 | 0 | 0 |
| Diocesis | 0 | 1 | 1 |

S5 context_examples.json has one fixture ABox: **one OfficeAppointment and one Person_E21**, neither a named pinned-core class. It demonstrates the interface, not authority to target those classes. OPA supplies ontology and optional few-shot context with budget truncation; full context cannot be assumed. Its staged prompt requires deterministic instance IRIs and no invention beyond the modelling plan. Its old namespace and “historians first” instruction are historical evidence superseded by Johannes's core-only direction.

S4: **8/8 Participation instances** have one actor and one role; **4/4 persons** have preferred names; **4/4 Factoids** assert an event/state. Only **3/4 Factoids** have explicit hasSource across alternatives: example 1's head Factoid lacks it. Example 1 has two hasAssertion links, from head and Regesta; its Vita has none. Example 2 has a standalone Regesta. These are important counterexamples to global completeness minima. Example 2 gives an archival source two @la labels, so even a later label rule should not assume one label per language.

## Candidate constraints: 13 core NodeShapes

This is a drafting list, not Turtle. One sh:NodeShape per target class; separate sh:property nodes let existence/type rules have different severities. **strict = sh:Violation**, warning = sh:Warning, info = sh:Info. `0..*` means no minimum/maximum; present values are still checked. `^p` is an inverse path. No numerical maximum below is an OWL axiom.

The 13 shapes cover the active structural/claim/participation chain. Place and Diocesis have no useful outgoing core paths; do not add empty shapes. Actor, Group and Institution enter through range reasoning, Interpretation through Assertion. Add specialised shapes when a concrete invariant exists.

| ID / core target | Core path and constraint | Severity | Historian intent and source evidence |
|---|---|---|---|
| C1 `rg:Assertion` | hasSource: class Fragment, 0..*; separate minCount 1 | strict class; warning min | Q4/Q11 contextual, **no exact Assertion counterpart**. K-3 supplies source on every OA Assertion; S4 explicit source on 3/4 Factoids. E7 188/200 citations, E8 172/200 dates; `10103172`, `10101884` have source without date. No event requirement on generic Assertion. |
| C2 `rg:Fragment` | ^hasSource: minCount 1, no maximum | info | Q4/Q10 contextual, **no exact counterpart**. K-3 OA targets used by Assertions. E1 text in 200/200; `10103172`, `10101884`, but text does not prove every Fragment is cited. Parent/unused fragments legitimate. Optional low-priority orphan diagnostic. |
| C3 `rg:RGStructuralElement` | hasAssertion: class Assertion, 0..*; hasLocationInArchive: class CurialUnitOfTransmission, 0..* | strict value classes; no minima | Q2/Q3/Q4/Q10. E7 188/200 matches; genuine cross-reference-only `10103520`, `10100269`. S4 Vita lacks hasAssertion; no forced archive/event/assertion count. |
| C4 `rg:PetitionerVita` | hasVitaHead: class PetitionerVitaHead, minCount 1; hasRegesta: class Regesta, minCount 1; hasRGStructuralElement: class RGStructuralElement, 0..* | strict classes; warning minima | Q1. E1 200/200 heads, E2 186/200 subentries; positives `10103172`, `10101884`; exceptions `11002622`, `11008877`. No maximum. Do not silently repair the broken subproperty hierarchy. |
| C5 `rg:PetitionerVitaHead` | ^hasVitaHead: class PetitionerVita, minCount 1; no max | strict class; warning min | Q1/Q2. E1 200/200, `10103172`, `10101884`. S4 example 1 links head; example 2 has no explicit vita/head. Partial proposal can omit parent. |
| C6 `rg:Regesta` | ^hasRegesta: class PetitionerVita, minCount 1; no max | strict class; warning min | Q1/Q3. E2 186/200; `10103172`, `10101884`; exceptions `11002622`, `11008877`. S4 example 2 is standalone. Archive rules inherited from C3. |
| C7 `rg:Factoid` | assertsEvent: class Event; assertsState: class State, 0..* each; alternative path (assertsEvent OR assertsState) minCount 1 | strict classes; warning min | Q4/Q2 contextual, **no exact Factoid counterpart**; S2 Factoid scope note is authority. S4 4/4 linked event/state, one RG ID. E3 54 provision-trigger entries, `10103053`, `10101286`: modelling opportunity, not graph completeness. Multiple events/states allowed. |
| C8 `rg:Event` | hasParticipation: class Participation; minCount 1, no max | strict class; warning min | Q12/Q4; S2 Event scope note specifies participation chain. S4 3/3 Event instances have participation. E3 54 provision hits with heads, `10103053`, `10101286`, but recipient identity unresolved. No required grantor, two actors, or benefice role on every Event. |
| C9 `rg:State` | hasParticipation: class Participation, 0..* | strict class; no min pending core review | Q6/Q8 contextual, **no exact counterpart**; S2 State scope note is authority. S4 one State/two participations. E6 diocese hit 167/200, `10101884`, `10103053`; no core membership path. Current property domain infers Event; do not introduce State/Event disjointness. |
| C10 `rg:Participation` | participatingActor: minCount 1, class Actor; inRole: minCount 1, class ActorRole. Separate optional maxCount 1 on each | strict minima/classes; warning maxima | Q12/Q6 contextual, **no exact counterpart**. S2 existential restrictions justify minima on a Participation deliberately created. S4 8/8 have one actor/role. E3 54 hits, `10103053`, `10101286`, do not count graph nodes. Missing actor in text means omit unsupported participation, never invent a person. Maxima are a proposed convention only. |
| C11 `rg:ActorRole` | ^inRole: minCount 1, no max or added class restriction | info | Q7/Q6 incomplete role/benefice chains. S4 five role occurrences used across alternatives; E6 office triggers 139/200, `10103172`, `10101884`, do not identify specific roles. Reusable/partial role graphs may be unattached. Optional orphan diagnostic. |
| C12 `rg:Person` | preferredNameForThePerson: datatype xsd:string when present, minCount 1; variantNameForThePerson: datatype xsd:string, 0..* | warning datatype pending core repair; warning preferred-name min | Q5 rejects unconditional strict names. S4 4/4 names, but E9 0/200 N. N. cannot override historian RG 5/1. Sample named heads `10103172`, `10101884` are not person-level counts. No family-name/office/diocese requirement. Resolve object-property/literal mismatch before tightening. |
| C13 `rg:CurialUnitOfTransmission` | hasLocationInArchive: class CurialUnitOfTransmission, 0..* | strict class; no min | Q10/Q11. E7 188/200 citation hits; `10103172`, `10101884` have source without date. S4 archive nodes are terminal; a minimum forces artificial chains. No date/folio/volume core path. |

All unprefixed paths/classes inside this table expand to `rg:`; xsd:string is the datatype, not sh:class. Strict Participation minima validate a chosen graph structure, not source completeness. All other source-completeness minima remain non-blocking. Candidate maxima and info orphan rules are optional review decisions, not established historian requirements.

## Provenance boundary and check profile

S8 K-3's assertion graph contains OA Annotation + core Assertion, hasSource to OA SpecificResource + core Fragment, selectors, quoted text and label bodies. This is classification data: **a term in oa:hasBody is not an rdf:type statement making its target Person/Event**. Annotation-only results mainly activate C1/C2. Do not invent historical instances from label bodies to satisfy shapes.

The separate provenance graph records the extraction graph as prov:Entity, its generation activity, document/label-list versions, used references, actual model and recorded times. Acceptance lives later in dataset-version metadata. **Do not require prov:wasGeneratedBy, prov:used, reviewer, model, approval or timestamps on each historical Person, Event, Factoid or Fragment in the assertion graph.** K-3 does not supply them there. Historical hasSource evidence and generation provenance are separate obligations; a PROV activity is not the Fragment source.

A shapes change set is content reviewed in module B; K-1 does not make it an extraction result. Set the shapes item's `inference: owl_2_rl` and check against pinned core plus intended data. Current check engine merges supplied model/data sources; it does not automatically mount knowledge-store provenance graphs. A provenance/package check would need those graphs explicitly and is outside these core-only candidates.

Do not require an Event on Assertion: valid K-3 classifying annotations would fail. C1's global source minimum stays warning because Assertion is broader than K-3 annotations and S4 includes a source-less head Factoid. K-3's stricter generated-annotation invariant remains an application contract; a later dedicated check needs explicit annotation scope.

## SHACL style and entailment

Use standard Core NodeShapes/property shapes with stable messages and severities. Use sh:path, sh:minCount, sh:maxCount, sh:class and sh:datatype where proposed. Inverse/alternative paths are Core features. Avoid closed shapes, exactly-one Event, or sh:xone between Event and State; core does not declare them disjoint.

Use language tags for source-facing labels (@la) and German descriptions (@de), retaining existing @en. Annotation languages do not imply a rule for every ABox literal. Preferred/variant names have xsd:string ranges and S4 uses untagged strings: **do not demand @la there**, since rdf:langString conflicts with that range. No label path is proposed in this core-property-only version. Later shared vocabulary rules can use rdf:langString and sh:languageIn while distinguishing source quotations, German explanations and names. Preserve source spelling; never translate to pass validation.

[W3C SHACL](https://www.w3.org/TR/shacl/) defines Core constraints and severity reporting. [pySHACL](https://github.com/RDFLib/pySHACL) implements Core with optional inference/advanced features. DMW materialises OWL 2 RL with `reasonable`, then calls pySHACL with inference="none", advanced=False, js=False, meta_shacl=False. Only Violation findings fail a DMW check; Warning/Info appear on a passing check. Use Core, not SHACL-AF rules/JavaScript. App checks are still needed: no candidate SHACL file was run during research.

OWL 2 RL matters for Person→Actor, Factoid→Assertion, structural-element→Fragment, subproperties and domain/range types. Existential restrictions do not supply missing named actor/role nodes; SHACL minima remain useful. **Range-derived types can make sh:class checks tautological**: wrong hasSource objects may infer Fragment. This does not prove correct identity or extraction. Keep TBox vocabulary individuals and embedded examples out of extracted data: they distort target counts. Show asserted versus inferred triples to the reviewer.

## Possible core extensions, for review

These are term proposals only; each needs a reviewed core extension before shapes. Taxonomy provides context, never executable targets or paths.

| Pattern | Historian evidence | Source evidence / caution |
|---|---|---|
| Provision with recipient and benefice | Q12/Q7 | E3 54 hits, 52 benefice proxy hits; inspected misses contain benefices. Event/Participation/ActorRole covers skeleton, but no Provision subtype or recipient/benefice role vocabulary is pinned. Start with warning completeness once reviewed; never demand a named pope just because one is implicit. |
| Vacancy reason attached to benefice | Q8 and descendants | E4 74 hits, 71 benefice proxy matches; misses include spelling/abbreviation gaps. Need vacancy representation and link to role/benefice; no direct core counterpart. |
| Amount and currency | Q9; tax:Waehrung definition | E5 71 currency hits, 70 restricted numeric matches; remaining entry has an amount in l. T. p. Core has neither Value/Amount/Currency classes nor amount/currency paths. Fictional decimal conventions are not an adopted extension. Review uncertainty, aggregation and multiple currencies first. |
| Office/institution/diocese chain | Q6/Q7/Q13; tax:Dioezese | E6 139 office/167 diocese matches; attachment untested. Classes exist, relation vocabulary missing. Keep fields optional; missing context may be historical. |
| RG volume/entry number; archival decomposition | Q1/Q11; tax:Fundstelle | E10 source identity 200/200; E7/E8 citation/date gaps. No core volume/number/folio/date properties. Use existing document/version/segment identity for DMW provenance; output timestamp is not a medieval date. |
| Source-near dates | S2 Factoid scope note; Q11; S3 absent/partial dates | E8 only 172 full-date matches plus detector misses. `rg:hasDate` in S4 is an acknowledged placeholder, **not** core. Review partial/uncertain dates as well as xsd:date before extension. |

## Risks and reviewer decisions

1. **Core defects:** name ObjectProperties have literal ranges; part properties reference undeclared hasVitaPart; State participation prose conflicts with Event-only domain. Record findings; do not silently repair ontology in shapes or switch to coreApplied.
2. **Unmodelled long tail:** 649 historical classes versus 19 core classes. Benefice/value/vacancy specialisations, offices and statuses remain references or possible extensions. Similar labels do not enact equivalence.
3. **Sparse usage evidence:** pinned examples are one entry in two alternatives; unpinned mockup is synthetic. These files cannot establish production's most-used classes. Scope follows demonstrated structure and K-3, not invented production frequencies.
4. **Trigger/segmentation limits:** co-occurrence is not attachment; province/provision ambiguity, OCR, missing spaces, abbreviated years, cross-references and RG10 header-only records limit tests. Unmatched is not automatically unmentioned.
5. **Partial graphs/reused roles:** parent/source/event/orphan diagnostics can be noisy in proposals. Prefer complete-entry scope; do not promote missing-neighbour warnings to errors without defining scope.
6. **Inference conceals errors:** domain/range entailment weakens class validation and can classify State as Event. Source quotes and asserted-triple visibility remain necessary.
7. **No invented provenance:** generated-at time is not event date; classification is not historical certainty; generation is not approval. Verify graph coverage independently of core completeness.

## Draft order for the in-app agent

**1 — Assertion (C1).** Start with K-3's recorded class. Check source value types and warn about missing evidence. Show a normal classifying annotation and S4's source-less head claim to explain scope.

**2 — Fragment (C2).** Optional source-use diagnostic only. Do not demand PROV generation links or quoted labels. Drop the info rule if parent fragments produce noise.

**3 — RGStructuralElement (C3).** Check present assertion/archive links. Vita and cross-reference text remain valid without invented claims or archive citations.

**4 — PetitionerVita (C4).** Type-check parts, warning about missing head/regesta with Q1 and RG10 segmentation examples visible. Do not bridge hasVitaPart silently.

**5 — PetitionerVitaHead (C5).** Non-blocking missing-parent diagnostic through the inverse core path. Head biographies need not assert events.

**6 — Regesta (C6).** Matching parent diagnostic and inherited C3 rules. Allow standalone regesta and cross-references.

**7 — Factoid (C7).** Validate event/state links and warn if neither occurs. Omit dates until core supports them. Generic OA Assertions do not inherit this expectation.

**8 — Event (C8).** Validate participation links, warning if empty. No provision-specific benefice or named grantor without reviewed terms and source evidence.

**9 — State (C9).** Validate present participation and show the Event-domain conflict as a core issue. There is no mandatory diocese link available.

**10 — Participation (C10).** Enforce actor/role existential obligations on created nodes. Proposed single-actor/single-role maxima stay non-blocking and require curator review.

**11 — ActorRole (C11).** Optional inverse inRole orphan diagnostic. Office/benefice roles do not require income, vacancy, institution or place.

**12 — Person (C12).** Warn on missing preferred name and provisional literal datatype policy. Preserve unnamed/partly named actors; resolve core mismatch before tightening.

**13 — CurialUnitOfTransmission (C13).** Validate supplied archive-location links, allowing terminal nodes and unfamiliar signatures. Require no unsupported date or infinite location chain.

## Taxonomy lookup during Workflow runs

When an agent proposes a new core class/property, show closest historian entries as **reference context** alongside active-core results. Return label, IRI, definition, editorial notes, examples, stringInRG/stringInRGX with language tags, superclass/superproperty, source commit/path. Label matches as exact lexical, abbreviation or semantic candidate. Retrieval never enacts alignment. Include ambiguous hits: `correct.` can indicate a Korrektor office or reformatio.

A cheap reviewable package is deterministic UTF-8 JSON Lines, one record per term, with a manifest pinning commit, path, schema version and normalisation. Separate `reference_taxonomy` from `active_core`. Keep original literal text/language/datatype and compact adjacency. Index normalised labels/alternatives/triggers in an exact/prefix map; SQLite FTS5 over labels, definitions and notes provides ranked search. Preserve abbreviation periods, Unicode and original forms. Treat RGX as text unless documented otherwise. Optional embeddings can improve recall later; a vector database is unnecessary for 649 classes and 113 domain properties.

Return bounded top-k with match reasons and nearest active-core candidates; expand long notes/examples on demand. Cache by taxonomy commit and query normalisation. Existing recorded-reference facts should identify the version consulted. Lookup remains advisory, not a hidden source of types/constraints. Another agent owns term matching and ontology-lookup skill; this brief specifies evidence/context needs only.

## Sample manifest

IDs below reproduce 20 selections per volume; suffixes are preserved. S4 entry 10100377 and historian test-pair RG 5/1 are supplemental, outside the 200-entry sample.

| Volume | Selected JSON entry keys |
|---|---|
| RG 1 | `10103172`, `10101884`, `10103053`, `10102670`, `10103351`, `10101286`, `10100871`, `10101972`, `10100256`, `10102666`, `10103520`, `10103260`, `10102029`, `10100336`, `10100607`, `10100132`, `10101322`, `10102083`, `10100834`, `10100269` |
| RG 2 | `10204034`, `10206997`, `10201480`, `10208943_AM_241`, `10203645`, `10208645`, `10203501`, `10202519`, `10200828`, `10200639`, `10202593`, `10201866`, `10204415`, `10207628`, `10206669`, `10204507`, `10203380`, `10207286`, `10201485`, `10205230` |
| RG 3 | `10300837`, `10300382`, `10300203`, `10302074`, `10300848`, `10301876`, `10300884`, `10301907`, `10301314`, `10300697`, `10301277`, `10300568`, `10300381`, `10300189`, `10301503`, `10300389`, `10300786`, `10300377`, `10301628`, `10300783` |
| RG 4 | `10400108`, `10409037`, `10411820`, `10406589`, `10414681`, `10408842`, `10410432`, `10408262`, `10406586`, `10410059`, `10402124`, `10411013`, `10402573`, `10406551`, `10406446`, `10403431`, `10412287`, `10410678`, `10402962`, `10404613` |
| RG 5 | `10507856`, `10505845`, `10507444`, `10506910`, `10507532`, `10507286`, `10503909`, `10503548`, `10500260`, `10500293`, `10508537`, `10503217`, `10501047`, `10508956`, `10509004`, `10502377`, `10505690`, `10502830`, `10500814`, `10501900` |
| RG 6 | `10605207`, `10605193`, `10601441`, `10603803`, `10604282`, `10604048`, `10604676`, `10601329`, `10602361`, `10600090`, `10605744`, `10605562`, `10602997`, `10602255`, `10602095`, `10605467`, `10603639`, `10605557`, `10603695`, `10604427` |
| RG 7 | `10702843`, `10700917`, `10701554`, `10701956`, `10701362`, `10700900`, `10701800`, `10702575`, `10700373`, `10701094`, `10701951`, `10701992`, `10700452`, `10702753`, `10700345`, `10701553`, `10702297`, `10701564`, `10702401`, `10701593` |
| RG 8 | `10800195`, `10801845`, `10803675`, `10801144`, `10805057`, `10800023`, `10803561`, `10802482`, `10804079`, `10805336`, `10804008`, `10803198`, `10800370`, `10803374`, `10802729`, `10800437`, `10804242`, `10802325`, `10803425`, `10804160` |
| RG 9 | `10904840`, `10903885`, `10904970`, `10901074`, `10900523`, `10901588`, `10905182`, `10900482`, `10901575`, `10901785`, `10902597`, `10902928`, `10906230`, `10904464`, `10901666`, `10900424`, `10904120`, `10905808`, `10905245`, `10902825` |
| RG 10 | `11007056`, `11001698`, `11002622`, `11008877`, `11005084`, `11001562`, `11002450`, `11004842`, `11007242`, `11002585`, `11005563`, `11007651`, `11005661`, `11000608`, `11003546`, `11007786`, `11006914`, `11003335`, `11001471`, `11007634` |
