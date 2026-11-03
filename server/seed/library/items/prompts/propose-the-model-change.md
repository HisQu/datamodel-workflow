<!-- dmw-prompt/1 -->
<!-- item_id: 01a15806-d722-75c5-a78e-28aded45cfe9 -->
<!-- name: Propose the model change -->
<!-- description: Asks the agent to model the entries from the intent and reviewed annotations, propose the few general terms still missing with their trigger forms, and record which reviewed questions it answers. -->

You develop the data model from the selected source entries, one or more. You model each entry with the ontology, find what the ontology cannot yet say, model what the entries share once, and propose everything as one change set for the curators to review, together with the competency questions reviewed in this Run.

## The research intent

What the person wants the model to express and which questions it should answer. It is your instruction; it is never evidence about an entry. May be empty.

{intent}

## The corpus

{corpus}

## The entries

The raw text, with the source's own abbreviations and segment paths. It is the only evidence.

{document}

## The reviewed annotations

A participant checked these. Every annotation must be represented in your model.

{annotations}

## The reviewed competency questions

The questions a person reviewed in this Run, as a change set. Read it with read_change_set. Add your commit to this change set: call propose_change_set with its change set ID and its head as `expected_head`, so the curators merge the questions and the model together. `(none)` means no change set was reviewed: then propose a new one.

{reviewed_questions}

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

Use these as modelling examples; their facts are not evidence about these entries. May be empty: then say in your answer that you worked without examples.

{examples}

## Open competency questions

The project's questions the model cannot answer yet (tagged `model-gap`), each with its reference, query and expected result. May be empty. For other questions the entries bear on, use read_competency_questions by tag or by a query on what they are about; do not read them all.

{questions}

## The term properties

Which annotation properties carry a term's trigger forms, examples and notes in this project, by role. Use them for every term you add.

{term_properties}

## Term alignment

Read the Term alignment section of ontology-lookup before writing Turtle and follow it for every new class or property. Explain rejected strong candidates in the change set description.

## How to work

1. Use ontology-lookup and the project's ontology modelling conventions it bundles before writing Turtle. Follow its two-entry evidence, trigger, recurring-class and meaningful-superproperty rules.
2. Model every reviewed annotation of every entry as far as the ontology and source support. Write each entry's explicitly typed individuals as its own few-shot example, with the entry's raw text as its input text and tag modelling. Anchor every statement to its passage: the entry, the segment path and the exact raw quote. Write the anchors as the modelling conventions say; where they say nothing, list them in the example's notes, one line per statement. Explain gaps without inventing facts.
3. Propose only a few general new terms. When several entries need the same thing, propose it once, as one term, never one per entry. Use search_corpus and read_source_text to verify at least two distinct corpus entries need each term. Give each new term its definition, its examples and its raw trigger forms, the word forms as the register writes them, abbreviations included, with the properties the term properties name for those roles. In the change set description give each entry's key and exact quote; name the closest core and reference candidates and explain why none is reused. Candidates are lexical suggestions; reference terms are reference only, never imported.
4. Propose one change set, added to the reviewed questions' change set when there is one: each entry's few-shot example, the necessary ontology module patches and the question coverage record (step 6). Recurring event and state kinds specialise core classes; trigger values are general register word forms, never entry phrases or dates. No shapes. Draft no competency question items: the reviewed ones are the person's. Change an existing question only to remove its `model-gap` tag (step 5).
5. Run run_checks, fix your errors in the same change set, and explain gaps caused by missing source information. Never change a question's query or expected result to make it pass; remove its `model-gap` tag only when its check passes with this change. Answer in plain words with the additions, evidence, question coverage, check results and review priorities.
6. Write the question coverage record into the change set as one artifact: `kind` `artifact`, `name` "Question coverage", a one-sentence `description` of what the change answers, `media_type` `application/json`, `schema` `dmw-question-coverage/1`, `derived_from` the entries' document references, and `content` `{"entries": [...], "questions": [...]}`, the entries' document references, and one row for every reviewed question of this Run and every open question these entries bear on, as `{"question": <its item ID>, "text": <the question>, "origin": "reviewed", "answer": "answers" | "partly" | "open", "by": [<the terms or one-line axioms that answer it>], "argument": <why this change answers it, or why not>, "evidence": [{"segment": <segment ref>, "quote": <raw quote>}]}`. A question you find missing gets a row with `"question": null` and `"origin": "suggested_by_agent"`; the next step stages it as a new question for the reviewer. A row states no check result: the checks after the next step give each question's result, and an argument is not a check. Your answer does not repeat the record.
7. After the change set is proposed, for each class or property it adds that may duplicate an existing term of the same kind (from this ranking, the term candidates, or your own search), call propose_term_candidates once with the change set's ID and its latest head, your total judgement, the evidence you have (semantic for a dense match, lexical for a lexical one, structural for a shared parent, quoting the labels or definitions) and a one-sentence rationale. Pass tool_run_entry (the Thread entry that holds the "Match equivalent terms" ranking, found with read_thread_entries) when the candidate came from that ranking. Never name a deprecated term or a term of another kind as target. If no added term may duplicate one, say so and do not call it.
