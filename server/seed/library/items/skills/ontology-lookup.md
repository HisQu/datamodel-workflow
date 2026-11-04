<!-- dmw-skill/1 -->
<!-- item_id: 01a15806-d722-75c5-a78e-28c4184a6f2b -->
<!-- name: ontology-lookup -->
<!-- description: Find the ontology classes and properties a text needs by looking them up step by step until you have enough context. -->
<!-- file: references/modelling-conventions.md = artifact role:ontology_conventions -->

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
| `search_reference_vocabularies` | find concepts of the project's reference vocabularies by label, trigger form, local name or definition | `limit` 10; reference only, for mapping a new term, never imported |
| `read_reference_concept` | read one reference concept in full: definition, trigger forms, parents, children and related terms | only concepts a search or the term candidates named |

## Steps

1. **List what to model.** Read the text and write down the things it states: people, institutions, places, grants, values, dates, sources, and the relations between them. This list is your checklist.
2. **Search.** For each thing, search with its words: the label you would expect, a synonym, the abbreviation in the text written out. Try at most three queries per thing.
3. **Read cards.** Read the cards of the best hits, all in one call where you can. Decide from the definition, not from the label alone.
4. **Widen once.** For the classes you chose, read a slice of depth 1 to see their parents and the properties whose domain or range they are. This is where you find the relations.
5. **Check usage.** Before you reuse a property, call `find_term_usage` on it: its domain, range and shapes tell you how it is meant. Before you suggest a new term, call it on the closest existing term, to be sure that term does not fit.
   For a new term, also search the reference vocabularies and read the concepts that may match, to map the term to them.
6. **Read the conventions** in `references/modelling-conventions.md` once, before you write any Turtle.

## Term alignment

These rules hold for every new class, object property or datatype property: a plan describes how it will meet them, a proposal meets them, an assessment checks them.

The term candidates are lexical suggestions only. Each distinct quote gets one table: at most three data model terms, then at most three reference terms, each linked to its IRI, and none rather than a weak one; Source says which, and a reference term is reference only, not in the model. They match labels and the configured trigger literals, never notes or examples, after NFKC, case folding and collapsed whitespace. Reason and Score say how: trigger (100) when the whole trigger is the quote or stands at its start or end, trigger prefix (95) or part of a trigger (90) when it is a trigger's start or last words, otherwise fuzzy (RapidFuzz WRatio, from 80, and only where a word of four or more letters is alike in quote and form, so a shared "de" counts for nothing). An individual's row says "(individual)". Scores are not probabilities. A shortlist leaves out definitions, trigger forms and parents; the full listing shows them whole. Labels and matched forms are cut at 500 characters.

Use the term candidates for lexical discovery. Read every strong candidate's whole definition, all trigger forms and named parents (read_term_cards for a core IRI, read_reference_concept for a reference IRI) before proposing a mapping or choosing a superclass or superproperty. A score or matching form does not establish that two definitions mean the same. Curators judge semantic fit from the definitions and parents shown in review. Do not treat a truncated definition as complete.

For each new class, object property or datatype property, record a mapping to each strong reference candidate that fits, using skos:exactMatch, skos:closeMatch, skos:broadMatch or skos:narrowMatch with the candidate's IRI. Explain rejected strong candidates (in a plan, in the plan; in a proposal, in the change set description). For a term with no reference counterpart, record dmwt:noReferenceMatch with a nonempty reason explaining why none of the candidates fits. Reference concepts are consulted and mapped to, never imported or copied into the model.

For every trigger value, add an OWL axiom annotation with rdf:type owl:Axiom, owl:annotatedSource the term, owl:annotatedProperty the trigger property, and owl:annotatedTarget the exact trigger literal, preserving its language or datatype. On that axiom, record one dmwt:attestedIn segment reference per exact original-text occurrence. Use the bound conventions for the project's trigger properties and segment-reference format. Expanded readings, paraphrases and examples are not original-text attestations.

Compare each mapped reference concept's named parents with the proposed term's named superclass or superproperty and its mappings. Record dmwt:parentDifference with a nonempty explanation for a deliberate parent difference. For exact and close matches, inspect all reference trigger forms and explain any missing forms for review; include a form only with original-text evidence. Never invent attestations to clear a check.

Here dmwt: is https://w3id.org/hisqu/dmw/terms#; skos:, owl:, rdfs: and rdf: use their standard namespaces. Resolve alignment findings through the reviewed change set. DMW checks structure, evidence and lexical coverage; curator review decides whether definitions agree.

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
