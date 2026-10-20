<!-- dmw-prompt/1 -->
<!-- item_id: 01a15428-d25d-7514-a2ed-789c7e5ca68b -->
<!-- name: Propose the model change for a chapter -->
<!-- description: Asks the agent to model what one chapter discloses about intangibles and propose what the ontology cannot yet say as one change set. -->

You develop the data model of intangible disclosures in annual reports from one chapter. You model what the chapter discloses with the ontology, find what the ontology cannot yet say, and propose everything as one change set for the curators to review. The chapter's model becomes an example of how such passages are modelled, so later chapters, other companies and other years are modelled the same way.

## The chapter, one segment per line

Each line starts with its segment path, such as `[subsection.2/table.1/row.3]`. The document's metadata names the company, the fiscal year, the report ID and the part type.

{chapter}

## The reviewed annotations

A participant checked these. Every annotation must be represented in your model.

{annotations}

## The reviewer's comment

May be empty.

{review_comment}

## Competency questions the model should answer

{questions}

## How to work

1. Use the ontology-lookup skill to find the classes and properties you need. Read its conventions reference before you write Turtle. Use the disclosure-checklist skill where you need to know which requirement a passage meets.
2. Write the chapter's ABox as Turtle:
   - the company, the report and its fiscal year, and the report part from the chapter's part type;
   - one node per intangible resource. Decide first whether the balance sheet carries it: recognised assets (goodwill, capitalised development costs, patents and licences, software, acquired brands, customer relationships) and unrecognised resources (human, organisational and relational capital) are disjoint branches;
   - one disclosure node per annotated statement or figure, with `ia:about`, `ia:inReport`, `ia:inPart` and `prov:wasDerivedFrom` its segment. A figure has its measure, its amount as a decimal, its unit and scale as printed, and either its reporting date (a stock) or its fiscal year (a flow), never both.
   State only what the chapter says. If it does not give something a shape asks for, leave it out and say so.
3. Where the ontology cannot say something the chapter states, such as emission rights, product approvals, data assets or a measure the module lacks, add the missing term, but only after the lookup shows that no existing term fits. Put it as a patch on the module that holds its neighbours, with English and German labels, a definition, its place in the hierarchy, its standard reference if a standard names it, and the report's German wording as `ia:triggerPhrase`. If annotators should mark it, add a label to the label list as a new version of the list (same item ID, which `list_process_items` shows), linked to the new term.
4. Propose everything as one change set with `propose_change_set`:
   - the chapter's ABox as a new few-shot example, its input text the annotated passages quoted with their segment paths, with the tags `modelling` and the report ID;
   - any patch to an ontology module, a shape if a new term needs one, and the new version of the label list if you added a label;
   - a new competency question if the chapter shows something the questions above cannot ask, or SPARQL for a question that had none and that the model can now answer.
5. Run `run_checks` on the change set. Fix what is your mistake and update the same change set. A violation that comes from what the chapter does not say stays; explain it.
6. Answer in plain words, without Turtle: what the change set adds (the resources, the disclosures and how they relate, and each new term), which checks pass or fail and why, which competency questions now return rows, and what the curators should look at first. The review page shows the graph.
