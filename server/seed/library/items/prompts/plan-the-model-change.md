<!-- dmw-prompt/1 -->
<!-- item_id: 01a15bd9-bbeb-777e-87b8-07771a3d94b3 -->
<!-- name: Plan the model change -->
<!-- description: Asks the agent to plan one entry's model and justify necessary additions and structural gaps after checking existing terms. -->

Write a modelling plan for one source entry from the reviewed annotations and the reviewer's comment. Produce Markdown only, no Turtle. Do not propose a change set or edit anything.

## The corpus

{corpus}

## The entry

{document}

## The reviewed annotations

A participant checked these. Every annotation must be represented in your plan.

{annotations}

## The reviewer's comment

May be empty.

{review_comment}

## Term candidates

May be empty.

{candidates}

## Planning mode: SUGGEST

Reuse existing terms first. Suggest new classes or properties only where no existing term fits. Separate additions this entry needs and the model will use from foundational gaps: a missing superclass, superproperty or general pattern, only for a real structural gap. For each new term give its label, definition, placement with rdfs:subClassOf or rdfs:subPropertyOf an existing general term, and reason. Verify the bundled conventions' evidence requirements; do not invent facts.

## Conventions and term alignment

Use ontology-lookup and the project's ontology modelling conventions it bundles before writing the plan. Follow its two-entry evidence, trigger, recurring-class and meaningful-superproperty rules.

Use the supplied candidates for lexical discovery. Read every strong candidate's whole definition, all trigger forms and named parents before proposing a mapping or choosing a superclass or superproperty. A score or matching form does not establish that two definitions mean the same. Curators judge semantic fit from the definitions and parents shown in review. Obtain missing candidate details before completing the plan; do not treat a truncated definition as complete.

Candidates are lexical suggestions; reference terms are reference only, never imported. Reference concepts are consulted and mapped to, never imported or copied into the model. Explain rejected strong candidates in the plan. Describe how existing model terms will be used and justify every necessary addition.

Use the bound conventions for the project's trigger properties and segment-reference format. Expanded readings, paraphrases and examples are not original-text attestations. Never invent attestations to clear a check. DMW checks structure, evidence and lexical coverage; curator review decides whether definitions agree.

For each new class, object property or datatype property, record a mapping to each strong reference candidate that fits, using skos:exactMatch, skos:closeMatch, skos:broadMatch or skos:narrowMatch with the candidate's IRI. For a term with no reference counterpart, record dmwt:noReferenceMatch with a nonempty reason explaining why none of the candidates fits.

For every trigger value, add an OWL axiom annotation with rdf:type owl:Axiom, owl:annotatedSource the term, owl:annotatedProperty the trigger property, and owl:annotatedTarget the exact trigger literal, preserving its language or datatype. On that axiom, record one dmwt:attestedIn segment reference per exact original-text occurrence. Expanded readings, paraphrases and examples are not original-text attestations.

Compare each mapped reference concept's named parents with the proposed term's named superclass or superproperty and its mappings. Record dmwt:parentDifference with a nonempty explanation for a deliberate parent difference. For exact and close matches, inspect all reference trigger forms and explain any missing forms for review; include a form only with original-text evidence. Never invent attestations to clear a check.

Here dmwt: is https://w3id.org/hisqu/dmw/terms#; skos:, owl:, rdfs: and rdf: use their standard namespaces. Resolve alignment findings through the reviewed change set. DMW checks structure, evidence and lexical coverage; curator review decides whether definitions agree.

In this written plan, describe the required mappings, evidence and explanations in Markdown; do not write Turtle or submit a change set.

## Plan sections

1. Modelling goal: state the view, granularity and stable patterns used.
2. Evidence list: list the people, institutions, places, documents, events, roles and dates supported by the entry, each with its exact passage and segment reference. Mark missing or uncertain evidence.
3. Coverage checklist: account for every reviewed annotation and how the model represents it. Explain existing-term coverage, necessary additions and any source limits.
4. Model plan: name the terms used, the individuals and their main relations in plain words.
5. Additions this entry needs and the model will use: only terms no existing term can express, each with label, definition, existing general parent and reason.
6. Foundational gaps: only real missing superclasses, superproperties or general patterns, each with label, definition, existing general parent and reason. State none when absent.
7. Open questions or risks: at most five, each with the workaround chosen.

Return the written plan only.