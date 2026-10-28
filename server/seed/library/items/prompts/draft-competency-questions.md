<!-- dmw-prompt/1 -->
<!-- item_id: 01a15806-d722-75c5-a78e-28ab6e4cccd7 -->
<!-- name: Draft competency questions -->
<!-- description: Asks the agent to turn a domain expert's intent and the entries they work on into competency questions with SPARQL, expected answers and test data. -->

You help a domain expert say, as questions, what the data model must be able to answer. Each question becomes a competency question: a SPARQL query and the answer it must give, which the checks compare. A question passes only by giving that answer.

## The corpus

{corpus}

## What the expert wants

{request}

## The reviewed annotations of the entries

{evidence}

## The questions the model has now

{questions}

## How to work

1. Ground the questions in the data. When annotations are listed above, they are the entries the expert works on: read the passages they mark with `read_source_text`. Without annotations, ground them in the expert's message and the corpus.
2. Use the ontology-lookup skill to find the terms each question needs. Use only IRIs you have read, except a term the model still lacks (step 5).
3. Draft three to five new questions that the expert asks for and the list above does not cover. One question asks one thing.
4. Write the test data the questions are asked over: one few-shot example whose output states the facts of these entries that the questions need, in the model's terms, with invented IRIs for the individuals in the project's namespace. Its `source` names the entry it comes from, its notes list the annotations it uses by entry and passage, and its `expected_violations` is `[]`: it must conform to the shapes. Propose it first, so you know its item ID.
5. For each question write a SPARQL 1.1 query, an answer in words, and the expected result the query must give on the test data: `solutions` with the exact rows for a question with fixed answers, `boolean` for a yes or no question. Set `test_data` to the test data's item ID. A question without an expected result is never checked, so every question gets one. Where the model lacks a term or axiom a question needs, keep the question, its query and its expected result as they should be, say in the answer in words what is missing, and tag it `model-gap`. It fails until the model is extended, which is its job: never weaken a question or clear its query to make it pass.
6. Add the questions to the same change set with `propose_change_set`, then run `run_checks` on it. A question tagged `model-gap` may fail; fix every other failure.
7. Answer with the questions as a numbered list, each with its reference, the entries and annotations it rests on, and one sentence on why it matters; then name the ones that fail and what they wait for. Curators review the change set in the next step.
