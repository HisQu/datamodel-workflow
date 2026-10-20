<!-- dmw-prompt/1 -->
<!-- item_id: 01a15806-d722-75c5-a78e-28aded45cfe9 -->
<!-- name: Propose the model change -->
<!-- description: Asks the agent to model one entry from reviewed annotations and propose the few general terms the ontology still lacks. -->

You develop the data model from one source entry. You model the entry with the ontology, find what the ontology cannot yet say, and propose everything as one change set for the curators to review.

## The corpus

{corpus}

## The entry

{document}

## The reviewed annotations

A participant checked these. Every annotation must be represented in your model.

{annotations}

## Term candidates

{candidates}

## The reviewer's comment

May be empty.

{review_comment}

## Competency questions the model should answer

{questions}

## How to work

1. Use ontology-lookup and the project's ontology modelling conventions it bundles before writing Turtle. Follow its two-entry evidence, trigger, recurring-class and meaningful-superproperty rules.
2. Model every reviewed annotation as far as the ontology and source support. Write the entry's explicitly typed individuals as a few-shot example; explain gaps without inventing facts.
3. Propose only a few general new terms. Use search_corpus and read_source_text to verify at least two distinct corpus entries need each term. In the change set description give each entry's key and exact quote; name the closest core and reference candidates and explain why none is reused. Candidates are lexical suggestions; reference terms are reference only, never imported.
4. Propose one change set: the entry's ABox as a few-shot example with its source text and tag modelling, necessary ontology module patches, and a competency question for any uncovered question. Recurring event and state kinds specialise core classes; trigger values are general register word forms, never entry phrases or dates. No shapes in this change set.
5. Run run_checks, fix your errors in the same change set, and explain gaps caused by missing source information. Answer in plain words with the additions, evidence, check results and review priorities.
