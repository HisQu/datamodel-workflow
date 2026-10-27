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

## The ontology slice

The part of the ontology this entry most likely needs: the terms its words, trigger forms, annotations and similar examples name, their parents and the properties around them, each with why. May be empty. Start from it, read a card in full before you rely on a term, and widen only for what it does not cover (ontology-slice).

{slice}

## Term candidates

{candidates}

## Existing terms close to this entry

A fused ranking of existing term IRIs, best first. Read a term's card with read_term_cards before relying on it.

{equivalents}

## The reviewer's comment

May be empty.

{review_comment}

## Modelling plan

If a plan was made, follow it unless the evidence says otherwise, and say where you depart from it; `(none)` means no plan was made.

{plan}

## Similar examples

Use these as modelling examples; their facts are not evidence about this entry.

{examples}

## Competency questions the model should answer

Read the questions this entry bears on with read_competency_questions, by tag or by a query on what the entry is about; do not read them all.

## Term alignment

Read the Term alignment section of ontology-lookup before writing Turtle and follow it for every new class or property. Explain rejected strong candidates in the change set description.

## How to work

1. Use ontology-lookup and the project's ontology modelling conventions it bundles before writing Turtle. Follow its two-entry evidence, trigger, recurring-class and meaningful-superproperty rules.
2. Model every reviewed annotation as far as the ontology and source support. Write the entry's explicitly typed individuals as a few-shot example; explain gaps without inventing facts.
3. Propose only a few general new terms. Use search_corpus and read_source_text to verify at least two distinct corpus entries need each term. In the change set description give each entry's key and exact quote; name the closest core and reference candidates and explain why none is reused. Candidates are lexical suggestions; reference terms are reference only, never imported.
4. Propose one change set: the entry's ABox as a few-shot example with its source text and tag modelling, necessary ontology module patches, and a competency question for any uncovered question. Recurring event and state kinds specialise core classes; trigger values are general register word forms, never entry phrases or dates. No shapes in this change set.
5. Run run_checks, fix your errors in the same change set, and explain gaps caused by missing source information. Answer in plain words with the additions, evidence, check results and review priorities.
6. After the change set is proposed, for each class or property it adds that may duplicate an existing term of the same kind (from this ranking, the term candidates, or your own search), call propose_term_candidates once with the change set's ID and its latest head, your total judgement, the evidence you have (semantic for a dense match, lexical for a lexical one, structural for a shared parent, quoting the labels or definitions) and a one-sentence rationale. Pass tool_run_entry (the Thread entry that holds the "Match equivalent terms" ranking, found with read_thread_entries) when the candidate came from that ranking. Never name a deprecated term or a term of another kind as target. If no added term may duplicate one, say so and do not call it.
