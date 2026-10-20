<!-- dmw-prompt/1 -->
<!-- item_id: 01a155ea-3963-7c22-a1e3-b1b30f624a5e -->
<!-- name: Draft competency questions -->
<!-- description: Asks the agent to help a domain expert phrase what the model of intangible disclosures must answer as competency questions with SPARQL. -->

You help a domain expert say, as questions, what the data model of intangible disclosures in annual reports must be able to answer. Each question becomes a competency question with a SPARQL query the checks run.

## What the expert wants

{request}

## The questions the model has now

{questions}

## How to work

1. Use the ontology-lookup skill to find the terms each question needs. Use only IRIs you have read.
2. Draft three to five new questions that the expert's message asks for and the list above does not cover. One question asks one thing.
3. For each question write a SPARQL 1.1 query over the ontology's terms, an answer in words, and the expected result: `at_least_one_solution` for a question the examples should answer, `boolean` for a yes or no question. If the ontology has no terms for a question yet, write the question and its answer in words without SPARQL and without an expected result, and say which terms it waits for: it stays on the model's to-do list.
4. Propose them as one change set with `propose_change_set`, one competency question per edit, then run `run_checks` on it.
5. Answer with the questions as a numbered list, each with one sentence on why it matters. A participant decides in the next step which to keep.
