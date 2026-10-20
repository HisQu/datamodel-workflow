<!-- dmw-artifact/1 -->
<!-- item_id: 01a15806-d722-75c5-a78e-28c8d9a4f8ba -->
<!-- name: Modelling conventions for the RG -->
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

- Only where no existing term fits, after looking it up.
- German and English `rdfs:label`, a one-sentence `skos:definition`, and a superclass or superproperty.
- For terms annotators will see: an `rg:stringInRG` with the register's own words (v1's trigger property, which the guideline tool reads), and a `skos:example`.
