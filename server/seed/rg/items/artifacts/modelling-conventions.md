<!-- dmw-artifact/1 -->
<!-- item_id: 01a15806-d722-75c5-a78e-28c8d9a4f8ba -->
<!-- name: Modelling conventions for the RG -->
<!-- description: How to extend the RG's core ontology: when to add a term or a module, the evidence a new term needs, and how to name it. -->
<!-- media_type: text/markdown -->
<!-- schema: markdown -->

# Modelling conventions

These conventions hold for every model of an entry of the Repertorium Germanicum (RG) with the core ontology 0.1.0. They follow v1's worked example (HisQu/Ontology-Development core@d9cb1be6, `docs/rg1-377.ttl`). The ontology-lookup skill bundles them; curators change them through review like any other item.

## Namespaces

| Prefix | Namespace | For |
|---|---|---|
| `rg:` | `https://hisqu.de/ontology#` | classes and properties (the TBox) |
| `rgd:` | `https://hisqu.de/data/` | individuals (the ABox) |

## Structure of an entry

- The entry (a Petentenvita) is one `rg:PetitionerVita`, with its head as `rg:PetitionerVitaHead` (`rg:hasVitaHead`) and each subentry as one `rg:Regesta` (`rg:hasRegesta`).
- Each structural element asserts what it says through an `rg:Factoid` (`rg:hasAssertion`). The factoid asserts events (`rg:assertsEvent`) or states (`rg:assertsState`) and names its source (`rg:hasSource`).
- An event links its actors through `rg:Participation` (`rg:hasParticipation`), each with `rg:participatingActor` and `rg:inRole` (an `rg:ActorRole`). Roles are shared individuals: one petitioner role, not one per entry.
- The archival reference at the end of a regest is an `rg:CurialUnitOfTransmission`, linked with `rg:hasLocationInArchive`; its label is the reference exactly as written.

## Individuals

- Every individual has an `rdf:type`. The shapes see the graph as written, without inference.
- IRIs start with the entry's RG key, then a short name from the text: `rgd:10100377-vita`, `rgd:10100377-regesta-1`, `rgd:10100377-colinus-voginelet`.
- Persons keep the register's spelling in `rg:preferredNameForThePerson`; other forms go in `rg:variantNameForThePerson`. Do not modernise or translate names.
- Labels of structural elements quote the source text (`@la`); other labels are in German and English.
- A diocese is an `rg:Diocesis` individual, labelled with the register's form ("Meten. dioc.") and the resolved name.

## What not to model

- Nothing the entry does not state. If a shape asks for something the text does not give, leave it out and say so; the check result shows the gap honestly.
- No inferred types or relations the ontology's axioms already give.
- A date the ontology cannot hold yet (0.1.0 has no `rg:hasDate`): say so and propose the term, rather than inventing a property silently.

## New terms

- Propose only a few general terms, where no existing term fits after lookup. Each new term must be needed by at least two distinct corpus entries. Verify the source texts and name both entry keys and exact supporting quotes in the change set description. One entry with several notices still counts as one entry.
- For each new term, name the closest core terms and reference vocabulary candidates and explain why none is reused. Lexical scores suggest candidates; definitions decide fit. Reference vocabularies remain reference only and are never imported.
- Model recurring kinds of events and states as subclasses of the core's Event and State classes, backed by the same two-entry evidence, rather than distinguishing every kind only by labels and properties.
- German and English `rdfs:label`, a one-sentence `skos:definition`, and a superclass or superproperty.
- For terms annotators will see: triggers using the properties in the bound `term_properties` trigger role with the register's general word forms and abbreviations, and a `skos:example`. Trigger values are never a single entry's phrase or a date. Keep entry-specific evidence in examples and source quotes.
- A superproperty must have a clear relation meaning of its own. Do not introduce an umbrella property over unrelated relations with a range such as `owl:Thing`.
- Keep shapes out of ontology modelling change sets. RG shapes are reviewed separately, using core terms only.
- Do not declare an unused `rgd:` prefix in TBox modules.

## RG reference vocabulary and trigger evidence

The project binds the historians' taxonomy through the `reference_vocabularies` role in RG bindings. Consult its concepts, full definitions, trigger forms and parents when proposing alignments. The taxonomy is bound reference material and is never imported into the model.

RG's `term_properties` trigger role contains `https://hisqu.de/ontology#stringInRG` and `https://hisqu.de/ontology#stringInRGX` (`rg:stringInRG` and `rg:stringInRGX`). The historians' taxonomy uses its own configured trigger IRIs, `http://hisqu.de/rg_ontology/ontology/stringInRG` and `http://hisqu.de/rg_ontology/ontology/stringInRGX`. These reference predicates remain in the reference context graph.

An RG attestation segment reference is `<document item id>@<exact document version>#<segment path>`. Copy the document and segment references returned by `read_source_text`; the entry's RG key is a lookup key, not a substitute for the document item ID and version. RG segment paths are `head`, `subentry.1`, `subentry.2` and so on. The original edition's exact text is the evidence. An expanded reading does not supply an original-text occurrence. Several notices separated by " - " can share one subentry segment; preserve its actual path.

## Module boundaries and names

Extend a module when new terms specialise its classes, answer its competency questions and are reviewed by its curators. Create a module when terms have their own competency questions, curators or review pace, can be reused independently, or come from another authority. For example, keep a core actor refinement with its existing questions and curators; separate an independently maintained specialist vocabulary.

Domain modules depend on the core, never the reverse; dependencies have no cycles. A new domain module keeps its terms in the project's ontology namespace unless they come from another authority, and declares the core modules it extends with `owl:imports`. Look for core and provenance terms first. The historians' taxonomy is reference only and is never imported. A module too large to review in one sitting is a sign to split.

Follow the six core names: �RG core: assertions, actors, places, sources�; �RG core: events, states, participations, roles�; �RG core: register structure and sources�; �RG core: persons, groups, institutions�; �RG core: factoids and interpretations�; and �RG core: dioceses�. Use the same scope-and-subject pattern: `RG core: <subjects>` for core material or `RG domain: <subjects>` for domain material, for example �RG domain: benefice appointments�. Keep another authority identifiable in its module name. Describe scope, not a task or version.

For process item reuse and boundaries, see [Process modelling conventions](Process%20modelling%20conventions).
