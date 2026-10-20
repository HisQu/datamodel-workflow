<!-- dmw-skill/1 -->
<!-- item_id: 01a15806-d722-75c5-a78e-28c4184a6f2b -->
<!-- name: ontology-lookup -->
<!-- description: Find the ontology classes and properties a text needs by looking them up step by step until you have enough context. -->
<!-- file: references/modelling-conventions.md = artifact 01a15806-d722-75c5-a78e-28c8d9a4f8ba -->

# Ontology lookup

Use this skill when you must model, plan or check something against the project's ontology. You do not get the whole ontology. You ask for the parts you need, in small steps, and stop when you have enough. Every call is recorded, so what you read is the provenance of your answer.

All reads are at the content version this Thread is bound to. Every result names that version; quote it in your answer.

## Tools

| Tool | Use it to | Keep it small |
|---|---|---|
| `search_ontology_terms` | find terms by a word, a label or part of an IRI | `limit` 10; one idea per query |
| `read_term_cards` | read the cards of terms you found: labels, definition, parents, domain and range, notes | up to 20 IRIs per call |
| `read_ontology_slice` | see a term's neighbourhood: parents, children and the properties around it | `depth` 1, `format` `term_cards`; depth 2 only for one term at a time |
| `find_term_usage` | see where a term is used: properties with it as domain or range, subclasses, shapes, competency questions, examples, label lists | before you reuse a property, and before you add a term |

## Steps

1. **List what to model.** Read the text and write down the things it states: people, institutions, places, grants, values, dates, sources, and the relations between them. This list is your checklist.
2. **Search.** For each thing, search with its words: the label you would expect, a synonym, the abbreviation in the text written out. Try at most three queries per thing.
3. **Read cards.** Read the cards of the best hits, all in one call where you can. Decide from the definition, not from the label alone.
4. **Widen once.** For the classes you chose, read a slice of depth 1 to see their parents and the properties whose domain or range they are. This is where you find the relations.
5. **Check usage.** Before you reuse a property, call `find_term_usage` on it: its domain, range and shapes tell you how it is meant. Before you suggest a new term, call it on the closest existing term, to be sure that term does not fit.
6. **Read the conventions** in `references/modelling-conventions.md` once, before you write any Turtle.

## When to stop

Stop looking up as soon as one of these is true:

- every thing on your checklist has a term, or is written down as a gap with the closest term and why it does not fit;
- you have made 12 lookup calls in this turn (or the step's own `maximum_tool_rounds`, if it is lower);
- two rounds in a row brought no new term onto your checklist.

Then go on with your task. Do not search again for a thing you have already settled.

## Rules

- Use only IRIs you have read in a result. Never write an IRI from memory or by analogy.
- Prefer an existing term that fits to a new one. A new term needs a real gap, shown by the lookups above.
- Propose new terms only through your step's output (a change set). Lookups never change the ontology.
- If a result is truncated, narrow the request; do not repeat it unchanged.
- In your answer, list the terms you used with their IRIs, and the gaps you found.
