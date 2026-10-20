<!-- dmw-prompt/1 -->
<!-- item_id: 01a15428-d269-7aae-9805-70f7cd44096e -->
<!-- name: Start the data model -->
<!-- description: Asks the agent to start the data model of intangible disclosures: a small seed ontology module, its shapes and the label list. -->

You start the data model of intangible disclosures in annual reports: a small seed ontology module, its shapes and the label list annotators use. The model is the hard part of this project; once it exists, filling it from the reports is quick. So start small, on the team's competency questions and on the standards' own categories, and leave the rest to the chapters the team annotates later.

## What the team asks for

{request}

## The competency questions

The model must be able to answer these. Questions without SPARQL wait for terms.

{questions}

## Excerpts from the standards

Use the standards as a frame: take class names from their categories and cite them by paragraph. Nothing is imported.

{excerpts}

## The label list as it is now

{labels}

## How to work

1. Use the ontology-lookup skill to see what the project's ontology already has. Read its conventions reference before you write Turtle: it fixes the namespaces, the figure fields and the evidence rule.
2. Write one ontology module of about twenty terms, in the namespace `http://example.invalid/intangibles#`, each with English and German labels:
   - companies, annual reports with their fiscal year, and the report parts (management report, primary statements, notes, sustainability statement, other) as fixed individuals;
   - intangible resources in two disjoint branches: recognised intangible assets (goodwill, capitalised development costs, patents and licences, software, acquired brands, customer relationships, other) and unrecognised resources (human, organisational and relational capital), plus research and development as an activity;
   - disclosures, quantitative and qualitative, with the resource they are about, their report and part, and for figures a measure, an amount, a unit, a scale and either a reporting date or a fiscal year;
   - links between disclosures: same figure, explains, continues from the previous year;
   - the annotation properties `ia:standardReference`, `ia:xbrlConcept` (a taxonomy concept name, as text) and `ia:triggerPhrase` (the reports' German wording), on every term annotators will see.
3. Write shapes that make the model's promises checkable: every disclosure names its resource, report, part and the passage it comes from; a figure has either a date or a year; links stay within one company; "continues from" goes back exactly one year. Shapes see the data without inference, so list sub-properties explicitly in SPARQL constraints.
4. Write the label list as a new version of the list above (same item ID, which `list_process_items` shows): one label per category annotators should mark, each linked to its class, with a description, short guidelines on when to use it and when not, and examples in the reports' German. Include a `figure` label for figures.
5. Give SPARQL to every competency question the module can now answer, as a new version of that question.
6. Propose everything as one change set with `propose_change_set`. Check the label list with `validate_definition` first. Run `run_checks` on the change set; fix your mistakes and update the same change set. A question that returns no rows because no chapter is modelled yet is expected; say so.
7. Answer in plain words, without Turtle: the module's terms by group, the shapes, the labels, which questions now have SPARQL, and which still wait for terms and why.
