<!-- dmw-prompt/1 -->
<!-- item_id: 01a15bd9-bbeb-777e-87b8-07771a3d94b3 -->
<!-- name: Plan the model change -->
<!-- description: Asks the agent to plan one entry's model from reviewed annotations using existing ontology terms only. -->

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

## Planning mode: STRICT

Introduce no new classes or properties. Use the existing terms. Where something cannot be said exactly, choose the closest existing term and justify the choice in the plan. Explain its limits without inventing facts.

## Conventions and term alignment

Use ontology-lookup and the project's ontology modelling conventions it bundles before writing the plan. Follow its two-entry evidence, trigger, recurring-class and meaningful-superproperty rules.

Use the supplied candidates for lexical discovery. Read every strong candidate's whole definition, all trigger forms and named parents before proposing a mapping or choosing a superclass or superproperty. A score or matching form does not establish that two definitions mean the same. Curators judge semantic fit from the definitions and parents shown in review. Obtain missing candidate details before completing the plan; do not treat a truncated definition as complete.

Candidates are lexical suggestions; reference terms are reference only, never imported. Reference concepts are consulted and mapped to, never imported or copied into the model. Explain rejected strong candidates in the plan. Describe how existing model terms will be used; introduce no new classes or properties.

Use the bound conventions for the project's trigger properties and segment-reference format. Expanded readings, paraphrases and examples are not original-text attestations. Never invent attestations to clear a check. DMW checks structure, evidence and lexical coverage; curator review decides whether definitions agree.

## Plan sections

1. Modelling goal: state the view, granularity and stable patterns used.
2. Evidence list: list the people, institutions, places, documents, events, roles and dates supported by the entry, each with its exact passage and segment reference. Mark missing or uncertain evidence.
3. Coverage checklist: account for every reviewed annotation and how the model represents it. Explain approximation with existing terms and any source limits.
4. Model plan: name the existing terms used, the individuals and their main relations in plain words. Justify the closest existing term wherever an exact expression is unavailable.
5. Open questions or risks: at most five, each with the workaround chosen.

Return the written plan only.