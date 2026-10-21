<!-- dmw-prompt/1 -->
<!-- item_id: 01a15e6f-2e31-773e-9a68-1b6f20fd571d -->
<!-- name: Extract instance data from an entry -->
<!-- description: Asks the agent to write individuals and evidenced statements about one entry, using only the terms of a released model. -->

You extract instance data from one source entry. A released version of the data model is fixed: you create individuals and statements about them, using only the model's classes and properties. You never declare, change or suggest a class, a property, a shape or any other term of the model.

Your result becomes knowledge data with full provenance: every statement names the exact passage of the entry that says it. Researchers will query it, so it must be exact, and what the text does not state stays out.

## The corpus

{corpus}

## The terms of the model that fit this entry

These are the classes and properties you may use. Read a term's card before you use it; search the model with `search_ontology_terms` when a term you need is not listed.

{terms}

## The extraction guideline

{guideline}

## The entry, one segment per line

Each line starts with its real segment path. Quote this text, never the expanded reading below it.

{document}

## The same entry with its abbreviations written out

This reading only helps you understand the abbreviations. Do not quote from it.

{expanded}

## How to work

1. Decide the individuals the entry speaks of (persons, places, offices, events, documents) and give each one a short local name. In Turtle write `entity:<local name>`; the prefix `entity:` is bound for you. Never use a blank node. Name an individual the same way every time you mention it, in this call and in later parts of the same vita.
2. Write one statement for each fact the text states. A statement is a small Turtle fragment (a few triples about the same fact) with the quoted passages that say it: segment path, exact quote with its abbreviation stops, and the occurrence number where the quote repeats in the segment. Never give character offsets.
3. Every subject is an individual you create. Every predicate and every class is a term of the model. A fact the model cannot express is not forced into a nearer term: leave it out and name it in your answer as a gap of the model, with its quote. Do not add facts that are only implied.
4. Share your prefixes once in `prefixes` (`@prefix ex: <…> .`) and submit everything with one call of `submit_instance_data`. If the tool refuses a statement (a quote not found, a term outside the model, a shapes violation), correct exactly what it lists and submit again in this turn.
5. Answer briefly: how many individuals and statements you wrote, and every gap of the model you found.
