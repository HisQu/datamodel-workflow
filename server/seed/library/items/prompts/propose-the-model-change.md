<!-- dmw-prompt/1 -->
<!-- item_id: 01a15806-d722-75c5-a78e-28aded45cfe9 -->
<!-- name: Propose the model change -->
<!-- description: Asks the agent to model the selected entries from reviewed annotations, account for each open competency question, and propose the few general terms the ontology still lacks. -->

You develop the data model from the selected source entries, one or more. You model each entry with the ontology, find what the ontology cannot yet say, model what the entries share once, and propose everything as one change set for the curators to review.

## The corpus

{corpus}

## The entries

{document}

## The reviewed annotations

A participant checked these. Every annotation must be represented in your model.

{annotations}

## The ontology slice

The part of the ontology these entries most likely need: the terms its words, trigger forms, annotations and similar examples name, their parents and the properties around them, each with why. May be empty. Start from it, read a card in full before you rely on a term, and widen only for what it does not cover (ontology-slice).

{slice}

## Term candidates

{candidates}

## Existing terms close to these entries

A fused ranking of existing term IRIs, best first. Read a term's card with read_term_cards before relying on it.

{equivalents}

## The reviewer's comment

May be empty.

{review_comment}

## Modelling plan

If a plan was made, follow it unless the evidence says otherwise, and say where you depart from it; `(none)` means no plan was made.

{plan}

## Similar examples

Use these as modelling examples; their facts are not evidence about these entries.

{examples}

## Open competency questions

The project's questions the model cannot answer yet (tagged `model-gap`), each with its reference, query and expected result. This change should make the model answer the ones these entries bear on. May be empty. For other questions the entries bear on, use read_competency_questions by tag or by a query on what they are about; do not read them all.

{questions}

## Term alignment

Read the Term alignment section of ontology-lookup before writing Turtle and follow it for every new class or property. Explain rejected strong candidates in the change set description.

## How to work

1. Use ontology-lookup and the project's ontology modelling conventions it bundles before writing Turtle. Follow its two-entry evidence, trigger, recurring-class and meaningful-superproperty rules.
2. Model every reviewed annotation of every entry as far as the ontology and source support. Write each entry's explicitly typed individuals as its own few-shot example; every statement rests on a passage you can name by entry and segment. Explain gaps without inventing facts.
3. Propose only a few general new terms. When several entries need the same thing, propose it once, as one term, never one per entry. Use search_corpus and read_source_text to verify at least two distinct corpus entries need each term. In the change set description give each entry's key and exact quote; name the closest core and reference candidates and explain why none is reused. Candidates are lexical suggestions; reference terms are reference only, never imported.
4. Propose one change set: each entry's ABox as a few-shot example with its source text and tag modelling, and the necessary ontology module patches. Recurring event and state kinds specialise core classes; trigger values are general register word forms, never entry phrases or dates. No shapes and no new competency questions in this change set: "Draft competency questions" writes those. Change an existing question only to remove its `model-gap` tag (step 5).
5. Run run_checks, fix your errors in the same change set, and explain gaps caused by missing source information. In the change set description give one row per open question these entries bear on: its reference, the entries it rests on, the term or axiom it lacked, what this change adds, and its check result. Never change a question's query or expected result to make it pass; remove its `model-gap` tag only when its check passes with this change. Answer in plain words with the additions, evidence, question coverage, check results and review priorities.
6. After the change set is proposed, for each class or property it adds that may duplicate an existing term of the same kind (from this ranking, the term candidates, or your own search), call propose_term_candidates once with the change set's ID and its latest head, your total judgement, the evidence you have (semantic for a dense match, lexical for a lexical one, structural for a shared parent, quoting the labels or definitions) and a one-sentence rationale. Pass tool_run_entry (the Thread entry that holds the "Match equivalent terms" ranking, found with read_thread_entries) when the candidate came from that ranking. Never name a deprecated term or a term of another kind as target. If no added term may duplicate one, say so and do not call it.
