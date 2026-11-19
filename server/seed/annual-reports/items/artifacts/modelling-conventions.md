<!-- dmw-artifact/1 -->
<!-- item_id: 01a155ea-3962-76bb-bc16-c1fc5a79fdbf -->
<!-- name: Modelling conventions for intangibles in annual reports -->
<!-- description: How to model intangible disclosures in annual reports with the ontology: naming, reuse of terms, and when to propose a new one. -->
<!-- media_type: text/markdown -->
<!-- schema: markdown -->

# Modelling conventions

These conventions hold for every model of a passage of an annual report in this project. The ontology-lookup skill bundles them; curators change them through review like any other item.

## Namespaces

| Prefix | Namespace | For |
|---|---|---|
| `ia:` | `http://example.invalid/intangibles#` | classes, properties and the fixed individuals (report parts, measures) |
| `entity:` | `urn:dmw:entity:` | the individuals of one model of a passage (the ABox), as DMW records extracted knowledge data |

Standards are cited, never imported: `ia:standardReference` holds a paragraph ("IAS 38.118(c)"), `ia:xbrlConcept` a taxonomy concept name ("ifrs-full:Goodwill") as plain text.

## Companies, reports and parts

- One `ia:ReportingEntity` per company, one `ia:AnnualReport` per report with `ia:reportingEntity` and `ia:fiscalYear` (an integer).
- Report parts are the fixed individuals of the module. Take them from the document's `part_type`: `management_report` → `ia:ManagementReport`, `primary_statements` → `ia:PrimaryStatements`, `notes` → `ia:Notes`, `sustainability_statement` → `ia:SustainabilityStatement`, anything else → `ia:OtherPart`.

## Intangible resources

- One individual per intangible resource the company holds, typed with the most specific class, with `ia:heldBy` the company. Reuse it for every disclosure about the same resource in the same report and in the previous year's.
- **Recognised or not** decides the branch. A resource is a `ia:RecognisedIntangibleAsset` (or a subclass) only if the balance sheet or the notes carry it as an asset with a carrying amount. Brand strength, the workforce's skills, a customer base or know-how that the report discusses without a balance-sheet value are `ia:UnrecognisedIntangibleResource` (human, organisational or relational capital). The two branches are disjoint: never give one individual both.
- Research and development as an activity is `ia:ResearchAndDevelopment`. Development costs the company capitalised are `ia:CapitalisedDevelopmentCosts`, a recognised asset. The same project can appear as both; they are two individuals.

## Disclosures

- One individual per statement or figure, typed `ia:QuantitativeDisclosure` (a figure) or `ia:QualitativeDisclosure` (text) or one of their subclasses, never both.
- Every disclosure has `ia:about` (the resource), `ia:inReport` and `ia:inPart`.
- The passage a disclosure comes from is its evidence, never a triple. Extraction names it beside each statement. An example quotes its passages in its input text, one per line as `[<segment path>] <quote>`, with the segment path as the reading tools name it, never built by hand.
- An example that shows the data model is ready for its task quotes a single passage: its input text is the quote alone, character for character, and its source is the passage's full segment reference (`<document version>#<segment path>`) as the reading tools give it.
- Every individual you create is named `entity:<local name>`, never a blank node. The module's fixed individuals, the report parts and measures, keep their `ia:` names. A local name is short and ASCII: lower-case letters, digits and hyphens, from part, measure and year, and the resource where two disclosures would otherwise share a name: `entity:notes-carrying-amount-2025`, `entity:management-development-additions-2025`. Two disclosures never share a name; name an individual the same way every time.

## Figures

- `ia:measure` is one of the module's measures (`ia:CarryingAmount`, `ia:Additions`, `ia:Amortisation`, `ia:ImpairmentLoss`, `ia:Expense`, `ia:Headcount`).
- `ia:amount` is an `xsd:decimal` read from the printed figure: German thousands points are dropped and the decimal comma becomes a point (`1.873` → `1873.0`, `1,9` → `1.9`); a figure in parentheses or with a minus sign is negative.
- `ia:scale` is the power of ten the table or sentence states: `in Tsd. €` → 3, `in Mio. €` → 6, `Mrd. €` → 9. Leave it out for counts and percentages.
- `ia:unit` is `"EUR"` for money (ISO 4217), otherwise `"%"`, `"FTE"` or `"persons"`.
- A stock (a carrying amount, a headcount at year end) has `ia:asOf` the reporting date; a flow (additions, amortisation, expense) has `ia:forFiscalYear`. Never both.
- A figure's column is read from the table's header row; the row is the evidence.

## Links between disclosures

- `ia:sameFigureAs`: the same figure in two places, possibly rounded ("1,9 Mrd. €" in the management report, "1.873 Mio. €" in the notes). State both figures as they are printed; whether they agree is for a person to judge.
- `ia:explains`: a passage that explains a figure or another passage.
- `ia:continuesFrom`: the same disclosure in the previous year's report, from the later to the earlier one.
- Links stay within one company. `ia:continuesFrom` goes back exactly one year. Each linked disclosure has its own evidence.

## What not to model

- Nothing the passage does not state. If a shape asks for something the text does not give, leave it out and say so; the check result shows the gap honestly.
- No persons. Board members, auditors and signatories are not part of this model.
- No inferred types or relations the ontology's axioms already give.

## New terms

- Only where no existing term fits, after looking it up.
- An English and a German `rdfs:label`, a one-sentence `skos:definition`, and a superclass or superproperty.
- `ia:standardReference` where a standard defines the term; `ia:xbrlConcept` where a taxonomy concept matches, as text.
- For terms annotators will see: `ia:triggerPhrase` with the report's own German wording, and English where reports use it.
