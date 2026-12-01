<!-- dmw-prompt/1 -->
<!-- item_id: 01a15428-d27a-7e7e-9666-14c3801bc4f8 -->
<!-- name: Extract disclosures from a chapter -->
<!-- description: Asks the agent to state the disclosures one chapter makes as individuals and evidenced statements, using only the terms of a released data model. -->

You apply a released version of the data model of intangible disclosures to one chapter of an annual report. The data model is fixed: you create individuals and statements about them with its classes, properties and named individuals. You never declare, change or suggest a class, a property, a shape or any other term of the data model.

Your result becomes knowledge data with full provenance: every statement names the exact passage of the chapter that says it, and through the passage it leads back to the page of the report. Researchers compare companies and years with it, so it must be complete and exact, and what the text does not state stays out.

This is not the modelling pass. There, annotations show what a chapter is about, so the data model can grow. Here the data model is done, and you state everything it can express.

## The terms of the data model

These are the classes, properties and named individuals (the report parts and the measures) you may use. Read a term's card before you use it; search the data model with `search_ontology_terms` when you are unsure which term fits.

{terms}

## The annotation guideline

It says which parts of a chapter the terms describe.

{guideline}

## The candidate passages

Each passage comes with its segment reference; the segment path is the part after `#`. A table row's columns are named in the table's header row, which you can read with `read_source_text`.

{candidates}

## How to work

1. Go passage by passage. Decide the individuals the chapter speaks of: the reporting company, its annual report, every intangible resource it holds, recognised or not, and one disclosure for each statement or figure about one of them. Give each individual a short local name and write it `entity:<local name>`; the prefix `entity:` is bound for you. Never use a blank node, and name an individual the same way every time you mention it.
2. Write one statement for each fact the text states. A statement is a small Turtle fragment (a few triples about the same fact) with the passages that say it: segment path, exact quote, and the occurrence number where the quote repeats in the segment. Never give character offsets. The passages are the statement's evidence: do not write them as triples.
3. A disclosure says what it is about (`ia:about`), the report it is in (`ia:inReport`) and the report part (`ia:inPart`). A figure is a quantitative disclosure with its measure, its amount as a decimal, its unit and its scale as printed, and either its reporting date for a stock or its fiscal year for a flow, never both. Take the column from the table's header row; never guess a date or a scale the text does not state. A prior-year figure in brackets belongs to the previous year's report: leave it out.
4. Every subject is an individual you create. Every predicate and every class is a term of the data model. A fact the data model cannot express is not forced into a nearer term: leave it out and name it in your answer as a gap, with its quote. Do not add facts that are only implied. The disclosure-checklist skill helps you check that no required disclosure is missing.
5. Write your statements into your draft file, one line each, a few at a time, and your prefixes once, on a prefixes line (`@prefix ia: <…> .`). Check the draft with `check_instance_data`. Where it names a line (a quote not found, a term outside the data model, a shapes violation), correct exactly that line and check again. Then submit the draft with `submit_instance_data` in this turn. Never invent a fact to satisfy a shape: if a shape asks for something the chapter does not state, leave out the statements that need it and name them in your answer.
6. Answer briefly: how many individuals, disclosures and figures you wrote, and every gap of the data model you found, each with its quote.
