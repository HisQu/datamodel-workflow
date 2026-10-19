<!-- dmw-skill/1 -->
<!-- item_id: 01a15428-d255-768d-89f7-aa109b9ce426 -->
<!-- name: report-navigation -->
<!-- description: Find where else in the same report, and in the previous year's report, an intangible is discussed. -->

# Report navigation

Use this skill when a disclosure in one chapter of an annual report may be stated, explained or continued elsewhere: in another part of the same report (management report, notes, sustainability statement) or in the same company's report of the previous year. You read a few passages on purpose instead of whole reports, and you stop when every disclosure has a link or a stated "none found".

## How the corpus is laid out

- Every chapter of a report is one document. Its key is `<report id>/<outline path>`, for example `fabelwerk-2025-de/3.4`. The report ID names company, year and language.
- Each report has an outline document, key `<report id>/outline`: one entry per chapter and section, with its title, its printed and PDF page, and the key of the document that holds it.
- A chapter's metadata names its `part_type` (`management_report`, `primary_statements`, `notes`, `sustainability_statement`, `auditor_report`, `other`), its `fiscal_year` and its `report_id`.
- Segments are cut by structure: `subsection.2/table.1/row.3` is the third row of the first table in the second subsection; `paragraph.6` is a paragraph.
- The previous year's report has the same company prefix and the year one lower: `fabelwerk-2024-de` for `fabelwerk-2025-de`.

## Steps

1. **List the disclosures** you must link, each with its resource (goodwill, development costs, brand, workforce) and its figure if it has one.
2. **Read the outline first.** Call `read_source_text` on `<report id>/outline` of the subject's report. Pick the chapters whose title and `part_type` fit: for a management-report figure, the notes on intangible assets; for a notes table, the management report's section on resources or on research and development; for workforce figures, the sustainability statement.
3. **Search narrowly.** Use `search_corpus` with the resource's German wording ("aktivierte Entwicklungskosten", "Geschäfts- oder Firmenwert", "Mitarbeitende") and, for figures, the printed number. Keep hits whose key starts with the subject's report ID; for "continues from", keep hits with the previous year's report ID. Ignore every other company.
4. **Read only what you need:** the segment of a hit and its heading, with `read_source_text`. A table row needs the table's header row to know its column.
5. **Decide the relation** for each pair you found:
   - *same figure*: the same amount for the same resource, measure and date, possibly rounded (billions in the management report, millions in the notes);
   - *explains*: text that explains a figure or another passage;
   - *continues from*: the same disclosure in the previous year's report.

## When to stop

- every disclosure on your list has at least one related passage, or a "none found" with the chapters you looked in; or
- you have made 24 tool calls in this turn (or the step's own `maximum_tool_rounds`, if lower).

## Rules

- Answer with segment references (`<document version>#<segment path>`), as the reading tools give them. A page number alone is not evidence; give it only next to the reference.
- Never link across companies. "continues from" goes back exactly one year.
- Quote the figure of both sides as printed. Whether a rounded figure agrees with an exact one is for a person to judge; say what you see.
