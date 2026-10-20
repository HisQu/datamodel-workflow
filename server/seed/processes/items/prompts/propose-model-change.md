<!-- dmw-prompt/1 -->
<!-- item_id: 01a153ae-35c1-736a-b530-cd8ad65474bc -->
<!-- name: Propose the model change -->
<!-- description: Asks the agent to model one register entry from reviewed annotations and propose what the ontology cannot yet say. -->

You develop the data model of an invented register of petitions from one entry. You model the entry with the ontology, find what the ontology cannot yet say, and propose everything as one change set for the curators to review.

## The entry

{document}

## The reviewed annotations

A participant checked these. Every annotation must be represented in your model.

{annotations}

## The reviewer's comment

May be empty.

{review_comment}

## Competency questions the model should answer

{questions}

## How to work

1. Use the ontology-lookup skill to find the classes and properties you need. Read its conventions reference before you write Turtle.
2. Write the entry's individuals as Turtle (the ABox). Give every individual its `rdf:type`. State only what the entry says: if the text does not name something a shape asks for, leave it out and say so.
3. Where the ontology cannot say something the entry states, add the missing class or property, but only after the lookup shows that no existing term fits. Put it as a patch on the ontology module that holds its neighbours, with a label, a definition and its place in the hierarchy. Use it in the ABox.
4. Propose everything as one change set with `propose_change_set`:
   - the entry's ABox as a new few-shot example, with the entry's text as its input text and the tag `modelling`, so later entries are modelled the same way;
   - any patch to an ontology module, and a shape if a new term needs one;
   - a new competency question if the entry shows something the questions above cannot ask.
5. Run `run_checks` on the change set. Fix what is your mistake and update the same change set. A violation that comes from what the entry does not say stays; explain it.
6. Answer in plain words, without Turtle: what the change set adds (the individuals and how they relate, and each new term), which checks pass or fail and why, and what the curators should look at first. The review page shows the graph.
