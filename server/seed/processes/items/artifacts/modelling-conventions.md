<!-- dmw-artifact/1 -->
<!-- item_id: 01a153ae-35c1-736a-b530-cd860fff2c32 -->
<!-- name: Modelling conventions for the fictional register -->
<!-- description: How to model the fictional register of petitions with its ontology: naming, reuse of terms, and when to propose a new one. -->
<!-- media_type: text/markdown -->
<!-- schema: markdown -->

# Modelling conventions

These conventions hold for every model of an entry of the invented register of petitions. The ontology-lookup skill bundles them; curators change them through review like any other item.

## Namespaces

| Prefix | Namespace | For |
|---|---|---|
| `pet:` | `http://example.invalid/petitions#` | classes and properties (the TBox) |
| `pd:` | `http://example.invalid/petitions/data/` | individuals (the ABox) |

## Individuals

- Every individual has an `rdf:type`. The shapes see the graph as written, without inference.
- IRIs are lowercase words joined by hyphens, built from what the text says: `pd:ortwin-fabelmann`, `pd:st-peter-sonstwo`.
- One individual per petition: the entry's key in lowercase with hyphens, then the petition's number: `pd:v12-0001-1`.
- One individual per grant, benefice, institution, place, value and register entry. A benefice is its own individual, attached to the church whose income it draws on (`pet:attachedTo`).
- Names keep the register's spelling, in `pet:hasName`. Do not modernise or translate them.
- Values: `pet:amount` as a decimal (`4.0`), `pet:currency` as the register writes it (`"fl."`).
- Dates: `pet:petitionDate` as `xsd:date`.

## What not to model

- Nothing the entry does not state. If a shape asks for something the text does not give, leave it out and say so; the check result shows the gap honestly.
- No inferred types or relations the ontology's axioms already give.

## New terms

- Only where no existing term fits, after looking it up.
- English `rdfs:label`, a one-sentence `skos:definition`, and a superclass or superproperty.
- For terms annotators will see: a `pet:triggerPhrase` with the register's own words, and a `skos:example`.
