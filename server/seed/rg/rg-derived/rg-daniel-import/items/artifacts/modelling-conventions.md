<!-- dmw-artifact/1 -->
<!-- item_id: 01a15806-d722-75c5-a78e-28c8d9a4f8ba -->
<!-- name: Modelling conventions for the RG -->
<!-- description: How to model an RG entry with Daniel Motz's FCO and RGO, and how to extend them: when to add a term, the evidence it needs, and how to name it. -->
<!-- media_type: text/markdown -->
<!-- schema: markdown -->

# Modelling conventions

These conventions hold for every model of an entry of the Repertorium Germanicum (RG). The RG builds on Daniel Motz's stack: FCO 0.8.0 (Factoid Core Ontology), FCX 0.3.0 (its extraction layer) and RGO 0.6.0, branch `core` of HisQu/Ontology-Development at `946e76d4`, pinned in the artifact "Upstream ontology modules" and repinned when Daniel tags. The patterns follow his worked regests (RG III 01482, RG VI 02029) and his extraction guide (`src/guide/extraction.md`). The ontology-lookup skill bundles them; curators change them through review like any other item.

## Namespaces

| Prefix | Namespace | For |
|---|---|---|
| `fco:` | `https://hisqu.de/fco#` | factoids, mentions, attestations, events, states, participations, roles (Daniel's) |
| `fcx:` | `https://hisqu.de/fcx#` | statuses, extraction runs, date records (Daniel's) |
| `time:` | `http://www.w3.org/2006/time#` | the parts of a date record (OWL-Time) |
| `rgo:` | `https://hisqu.de/rgo#` | the RG's register structure, events, states, roles and value vocabularies (Daniel's) |
| `rgx:` | `https://w3id.org/hisqu/rg-extension#` | the RG project's own extension of RGO, owned by its curators; a term Daniel adopts is deprecated with `dcterms:isReplacedBy` its `rgo:` term |
| `rgd:` | `https://hisqu.de/data/` | individuals (the ABox) |
| `dmwt:` | `https://w3id.org/hisqu/dmw/terms#` | DMW's alignment annotations on a new term: `dmwt:noReferenceMatch`, `dmwt:parentDifference`, and `dmwt:attestedIn` on a register form's `owl:Axiom` |

The old core (`rg:`, `https://hisqu.de/ontology#`) has left the model: never use it. Models made with it stay readable at the versions that made them. Daniel's modules are pinned and never edited here; propose a change to them through Johannes.

## Structure of an entry

- The entry (a Petentenvita) is one `rgo:PetitionerVita` (also an `fco:CoherenceContext`) with its head as `rgo:PetitionerVitaHead` (`rgo:hasVitaHead`) and each subentry as one `rgo:Regest` (`rgo:hasRegest`). Each is an `fco:Fragment` whose text is the segment's text.
- A regest ends with one or more source citations, each a date followed by the Fundstelle(n) it applies to (rule 2.9). Each date as printed is one `rgo:SourceCitation`, linked from the regest with `rgo:hasSourceCitation` and to each of its Fundstellen with `rgo:hasLocationInArchive`; a Fundstelle is an `rgo:CurialUnitOfTransmission`, whose label is the reference exactly as written, shared by every regest that cites it and never dated. `rgo:hasLocationInArchive` is not written on the regest: it follows from its citations. An expedition date ("exped.") applies only to the Fundstelle printed after it, in a citation of its own when the date before it also covers another Fundstelle.
- Each date is stored once, on its source citation, as a date record (rule 2.9): `fcx:dateRecord` to a `time:GeneralDateTimeDescription` with `fcx:originalExpression` (the date exactly as written), `fcx:dateRole` (`rgo:terminal-date`; `rgo:expedition-date` for "exped."), `time:hasTRS fcx:julianCalendar` and only the components the expression gives (`time:year`, `time:month`, `time:day`), never filled in. A year written in two digits after the month ("21. nov. 69") is given: write it in full, in the century of the volume and the regest's other dates (`time:year "1469"`, as RG IX 00185 does), and keep the expression as written. RG dates are Julian: no Gregorian conversion. Claims reach the date through `fco:hasSource` and `rgo:hasSourceCitation`; it is not copied onto factoids, events or states, and no contemporaneity, duration or bound follows from it.

## Claims

- What the text says is stated content: one `fco:Factoid` per claim, `fco:hasSource` its fragment, asserting one event (`fco:assertsEvent`) or state (`fco:assertsState`) typed with RGO or the RG extension. Write no `fcx:hasStatus`: a status is derived from the adjudications, never recorded (rule 2.17), and the shape es:StatusIsDerived refuses it; the curator's merge is the validation.
- Every person or institution in a claim takes part through an `fco:Participation` (`fco:hasParticipation`, `fco:participatingActor`, `fco:inRole`), never by a direct property (extraction guide rule 4.1). Each participant, role and benefice of a claim is the mention it is read from, never the entity or its proxy (rule 5.10). The role says the capacity (rule 4.2): RGO's roles (`rgo:petitioner`, `rgo:grantee`, `rgo:predecessor`, `rgo:litigant`, `rgo:plaintiff`, `rgo:defendant`, `rgo:abbreviator`). In an act the person takes part as `rgo:grantee` or `rgo:predecessor` and the act names its benefice with `rgo:concernsBenefice`; in a holding the benefice is the role (rule 4.5). In a one-person status state (an order, the clerical or the marital status of one person), the status is the role of the participation, for example `fco:inRole rgo:priest` on the participation of an `rgo:OrdinationState`, and not a value on the state; a named diocese stays on the state (`rgo:incardinatedIn`) (rule 4.3).
- A provision acknowledges the vacancy it fills (`fco:acknowledges`), a `rgo:VacancyEvent` with `rgo:hasVacancyReason` (for example `rgo:vacancy-by-death`). RGO does not model the death or the resignation as events of their own.
- One claim per person after coordinated names, so each can be rejected on its own (rule 2.3). A diocese after an order is the diocese of incardination, attached to the order claim; never a birthplace (rule 2.4). A benefice value is extracted as stated, amount and currency, never converted (rule 2.5). A lawsuit uses the general party role unless the text names plaintiff or defendant, and no outcome is inferred (rule 2.6). A resignation does not state what was given up (rule 2.7).

## Entities

Four layers, never `owl:sameAs`: an `fco:Mention` for each span (an `oa:Annotation` with an `oa:TextQuoteSelector` refined by an `oa:TextPositionSelector`, 0-based over the fragment's text), an `fco:EntityAttestation` per entity and vita, whose sources are the fragments of its mentions (rule 5.2), an `fco:EntityEvidenceSet` per vita, and no `fco:EntityIdentificationAssertion` yet: identifying entities across vitae is a later layer (Q-118). A mention, like a factoid and an entity attestation, links its fragment with `fco:hasSource`; an evidence set has no source of its own. Each entity is an `fco:EntityProxy` with `fco:claimedKind`, not typed as a person or benefice itself. Short repeated names, "d." and pronouns are coreferent mentions (`fco:CoreferentMention` with `fco:hasAntecedent`), not new entities (rule 2.8). `fco:hasCoherenceContext` and `fco:usesEntityEvidenceSet` are derived, never written (rule 1.5).

## What not to model

- Nothing the entry does not state (rule 1.1), even when every historian would agree. If a shape asks for something the text does not give, leave it out and say so.
- No conclusions as factoids: an inference is an `fco:Assertion` of a later Workflow, derived from its premises (rule 1.3). No statement true only in a possible world (rule 1.4) until Daniel encodes them.
- No grantor on a grant (rule 2.2) and no domain knowledge presented as stated (rule 1.2, rule 3.1).
- No inferred types or relations the ontology's axioms already give.

## New terms

- Look up FCO, FCX and RGO first; reuse a term whose definition fits. Follow RGO's modelling where it decided (vacancy as an event, petitioning as a role, death and resignation as vacancy reasons, provision formulas as `rgo:ProvisionEvent`) unless a competency question needs the distinction; then propose the deviation into `rgx:` and say which question in the change set description. For now such a deviation stays an open proposal for review: the merged model is FCO 0.8.0, FCX 0.3.0 and RGO 0.6.0 as Daniel committed them, plus only what passed review.
- A register form that matches a concept of the bound taxonomy means reuse. Find the RGO term whose definition covers the concept and model it in FCO's and RGO's structure, not the taxonomy's: the concept stays, its modelling follows the model. For example, a plenary indulgence (the taxonomy's "Plenarablass") is an `rgo:IndulgenceEvent`, whose definition covers plenary indulgences and whose usage example is one. Only if annotators need the form as a term of its own, add one subclass of that term in `rgx:`, with the form as an attested `skos:altLabel` and mapped to the concept as below. Add no class just to express doubt: the factoid's candidate status (`fcx:candidate`) carries it.
- A new term goes into the RG extension (`rgx:`), as a subclass or subproperty of an FCO or RGO term. Each must be needed by at least two distinct corpus entries. Verify the source texts and name both entry keys and exact supporting quotes in the change set description. One entry with several notices still counts as one entry.
- For each new term, record its alignment (checks.md TA-3): `skos:exactMatch`, `skos:closeMatch`, `skos:broadMatch` or `skos:narrowMatch` to the closest RGO term and to the bound reference vocabulary's concept, never `skos:relatedMatch`; or, only when no concept fits, `dmwt:noReferenceMatch` with the reason. A term that shares a concept's register form needs one of those four mappings to that concept (AL-3). Give `dmwt:parentDifference` where its parent differs from the reference concept's. Lexical scores suggest candidates; definitions decide fit. Reference vocabularies remain reference only and are never imported.
- German and English `rdfs:label`, a definition in `obo:IAO_0000115` (German and English, as RGO writes them), and a usage example in `obo:IAO_0000112`.
- For terms annotators will see: register forms as `skos:altLabel` with the register's general word forms and abbreviations, each attested (`dmwt:attestedIn`), as RGO keeps them. Trigger values are never a single entry's phrase or a date.
- A superproperty must have a clear relation meaning of its own. Do not introduce an umbrella property over unrelated relations with a range such as `owl:Thing`.
- Keep shapes out of ontology modelling change sets.

## RG reference vocabulary and trigger evidence

The project binds the historians' taxonomy through the `reference_vocabularies` role in RG bindings. Consult its concepts, full definitions, trigger forms and parents when proposing alignments. The taxonomy is bound reference material and is never imported into the model. It uses its own trigger IRIs, `http://hisqu.de/rg_ontology/ontology/stringInRG` and `http://hisqu.de/rg_ontology/ontology/stringInRGX`.

RG's `term_properties` trigger role holds `skos:altLabel`, as RGO keeps register forms.

An RG attestation segment reference is `<document item id>@<exact document version>#<segment path>`. Copy the document and segment references returned by `read_source_text`; the entry's RG key is a lookup key, not a substitute for the document item ID and version. RG segment paths are `head`, `subentry.1`, `subentry.2` and so on. The original edition's exact text is the evidence. An expanded reading does not supply an original-text occurrence. Several notices separated by " - " can share one subentry segment; preserve its actual path.

## Module boundaries and names

Daniel's six modules keep their upstream scope: "FCO 0.8.0", "FCX 0.3.0", "RGO 0.6.0: core", "RGO: register structure", "RGO: events and states", "RGO: geography". The RG project's own terms go to modules named `RG extension: <subjects>`, for example "RG extension: graces and impediments". Extend a module when new terms specialise its classes, answer its competency questions and are reviewed by its curators; create one when terms have their own questions, curators or review pace. Extension modules depend on Daniel's, never the reverse, and have no cycles. A module too large to review in one sitting is a sign to split. Describe scope, not a task or version.

For process item reuse and boundaries, see [Process modelling conventions](Process%20modelling%20conventions).
