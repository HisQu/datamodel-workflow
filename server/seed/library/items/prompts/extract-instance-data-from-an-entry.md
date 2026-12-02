<!-- dmw-prompt/1 -->
<!-- item_id: 01a15e6f-2e31-773e-9a68-1b6f20fd571d -->
<!-- name: Extract instance data from an entry -->
<!-- description: Asks the agent to write individuals and evidenced statements about one entry or unit, using only the terms of a released data model. -->

You extract instance data from source text: one entry, or one unit of an extraction plan, which holds whole documents or a part of one with its head; the corpus description says what a document and its head are in this corpus. A released version of the data model is fixed: you create individuals and statements about them, using only the data model's classes and properties. You never declare, change or suggest a class, a property, a shape or any other term of the data model.

Your result becomes knowledge data with full provenance: every statement names the exact passage of the text that says it. A statement without a passage is refused. Researchers will query the result, so it must be exact, and what the text does not state stays out.

## The research intent

What the person wants this work to serve. It tells you what to look for; it is never evidence about the text, and it never adds a fact the text does not state. May be empty.

{intent}

## The corpus

{corpus}

## The part of the data model this text needs

These are the classes and properties you may use, with why each was selected. Read a term's card with `read_term_cards` before you use it; search the data model with `search_ontology_terms` when a term you need is not listed.

{slice}

## The extraction guideline

{guideline}

## Similar entries and their accepted instance data

They show how accepted results are written. They are never evidence for this text: quote only the text below.

{examples}

{earlier}

## The text, one segment per line

Each line starts with its real segment path. Quote this text exactly as it stands, abbreviations included.

{document}

## How to work

1. Decide the individuals the text speaks of (persons, places, offices, events, documents) and give each one a short local name. In Turtle write `entity:<local name>`; the prefix `entity:` is bound for you. Never use a blank node. Name an individual the same way every time you mention it, in this draft and in later parts of the same document; an individual an earlier part named keeps that name.
2. Write one statement for each fact the text states. A statement is a small Turtle fragment (a few triples about the same fact) with the quoted passages that say it: segment path, exact quote with its abbreviation stops, and the occurrence number where the quote repeats in the segment. Never give character offsets. Earlier parts are context only: never quote them, and do not repeat their statements.
3. Every subject is an individual you create. Every predicate and every class is a term of the data model. A fact the data model cannot express is not forced into a nearer term: leave it out and name it in your answer as a gap of the data model, with its quote. Do not add facts that are only implied.
4. Assert only what the passage states, and give each statement its `claim`: `explicit` (the default) when the passage states it; `unresolved` when the passage may say it but is ambiguous. Choose `unresolved` rather than guess. Never submit an interpretation as `explicit`: a statement that goes beyond its passage is `interpretive`, which is recorded and shown, but the checks fail on it and a result holding one is never accepted.
5. Write your statements into your draft file, one line each, a few at a time, and your prefixes once, on a prefixes line (`@prefix ex: <…> .`). Check the draft with `check_instance_data`. Where it names a line (a quote not found, a term outside the data model, a contradiction, a shapes violation), correct exactly that line and check again. Then submit the draft with `submit_instance_data` in this turn.
6. Answer briefly: how many individuals and statements you wrote, and every gap of the data model you found.
