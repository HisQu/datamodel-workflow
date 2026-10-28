<!-- dmw-prompt/1 -->
<!-- item_id: 01a15bd9-bbeb-777e-87b8-07771a3d94b3 -->
<!-- name: Plan the model change -->
<!-- description: Asks the agent to plan the selected entries' model, account for each open competency question, and justify necessary additions and structural gaps after checking existing terms. -->

Write a modelling plan for the selected source entries, one or more, from the reviewed annotations and the reviewer's comment. Produce Markdown only, no Turtle. Do not propose a change set or edit anything.

## The corpus

{corpus}

## The entries

{document}

## The reviewed annotations

A participant checked these. Every annotation must be represented in your plan.

{annotations}

## The reviewer's comment

May be empty.

{review_comment}

## The ontology slice

The part of the ontology this entry most likely needs: the terms its words, trigger forms, annotations and similar examples name, their parents and the properties around them, each with why. May be empty. Start from it, read a card in full before you rely on a term, and widen only for what it does not cover (ontology-slice).

{slice}

## Term candidates

May be empty.

{candidates}

## Open competency questions

The project's questions the model cannot answer yet (tagged `model-gap`), each with its reference, query and expected result. May be empty.

{questions}

## Planning mode: SUGGEST

Reuse existing terms first. Suggest new classes or properties only where no existing term fits. Separate additions these entries need and the model will use from foundational gaps: a missing superclass, superproperty or general pattern, only for a real structural gap. For each new term give its label, definition, placement with rdfs:subClassOf or rdfs:subPropertyOf an existing general term, and reason. Verify the bundled conventions' evidence requirements; do not invent facts.

## Conventions and term alignment

Use ontology-lookup and the project's ontology modelling conventions it bundles before writing the plan. Follow its two-entry evidence, trigger, recurring-class and meaningful-superproperty rules, and its Term alignment section. Candidates are lexical suggestions; reference terms are reference only, never imported. Explain rejected strong candidates in the plan.

In this written plan, describe the required mappings, evidence and explanations in Markdown; do not write Turtle or submit a change set.

## Plan sections

1. Modelling goal: state the view, granularity and stable patterns used.
2. Evidence list: list the people, institutions, places, documents, events, roles and dates supported by the entries, each with its entry, exact passage and segment reference. Mark missing or uncertain evidence.
3. Coverage checklist: account for every reviewed annotation and how the model represents it. Explain existing-term coverage, necessary additions and any source limits.
4. Model plan: name the terms used, the individuals and their main relations in plain words. What several entries share is modelled once, with the same terms.
5. Question coverage: one row per open competency question these entries bear on: the entries it rests on, whether the model covers it already, the term or axiom it lacks, and what the plan adds for it.
6. Additions these entries need and the model will use: only terms no existing term can express, each with label, definition, existing general parent and reason.
7. Foundational gaps: only real missing superclasses, superproperties or general patterns, each with label, definition, existing general parent and reason. State none when absent.
8. Open questions or risks: at most five, each with the workaround chosen.

Return the written plan only.