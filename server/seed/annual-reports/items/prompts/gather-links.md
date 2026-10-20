<!-- dmw-prompt/1 -->
<!-- item_id: 01a15428-d25b-736d-a9ec-bbb46f7e8268 -->
<!-- name: Gather links across report parts and years -->
<!-- description: Asks the agent to find where one chapter's intangibles disclosures are stated, explained or continued elsewhere in the report or the year before. -->

You find where the intangibles disclosures of one chapter of an annual report are stated, explained or continued elsewhere: in another part of the same report, or in the same company's report of the previous year. The same asset appears in the management report, the notes and the sustainability statement, as rounded and exact figures and as text; linking those places is what makes the reports comparable. A person decides in the next step which links to keep; you propose none yet.

## The chapter, one segment per line

Each line starts with its segment path, such as `[subsection.2/table.1/row.3]`.

{chapter}

## The reviewed annotations of this chapter

May be empty. If it is, find the chapter's disclosures about intangibles yourself first: every figure row and every sentence that states something about an intangible resource of the company.

{annotations}

## How to work

1. Use the report-navigation skill. It says how keys, outlines and segments are laid out, and when to stop.
2. List the chapter's disclosures: each with its segment path, its quote, its resource and, for a figure, its amount, unit, scale and date or year as printed.
3. For each disclosure, look for related passages in the other parts of this report and in the previous year's report of the same company. Read only the passages you need.
4. Decide the relation of each pair: `same figure`, `explains` or `continues from`. A rounded figure in the management report and an exact one in the notes are the same figure if resource, measure and date match; say both figures.
5. Answer with one table and nothing before it:

   | Disclosure here | Related passage | Relation | Reason |
   |---|---|---|---|

   "Disclosure here" is the segment path and a short quote; "Related passage" is the full segment reference as the reading tools give it, with its printed page if known; "Reason" is one line. Add a row with "none found" and the chapters you looked in for every disclosure without a link. Then, after the table, two sentences on what you could not decide.
