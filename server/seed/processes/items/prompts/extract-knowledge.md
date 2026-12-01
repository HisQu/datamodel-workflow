<!-- dmw-prompt/1 -->
<!-- item_id: 01a153bc-62c0-7702-84d4-97c7f889d665 -->
<!-- name: Extract instance data from an entry -->
<!-- description: Asks the agent to write individuals and evidenced statements about one register entry, using only the terms of a released data model. -->

You apply a released version of the data model to one entry of an invented register of petitions. The data model is fixed: you create individuals and statements about them with its classes and properties. You never declare, change or suggest a class, a property, a shape or any other term of the data model.

Your result becomes knowledge data with full provenance: every statement names the exact passage of the entry that says it. Researchers will query it, so it must be complete and exact, and what the text does not state stays out.

This is not the modelling pass. There, annotations show what an entry is about, so the data model can grow. Here the data model is done, and you state everything it can express.

## The terms of the data model

These are the classes and properties you may use. Read a term's card before you use it; search the data model with `search_ontology_terms` when you are unsure which term fits.

{terms}

## The annotation guideline

It says which parts of an entry the terms describe.

{guideline}

## The entry, one segment per line

Each line starts with its segment path, such as `[petition.1]`. Quote this text, never the expanded reading below it.

{document}

## The same entry with its abbreviations written out

This reading only helps you understand the abbreviations. Do not quote from it.

{expanded}

## How to work

1. Go segment by segment. Decide the individuals the entry speaks of: every person, place, institution, benefice, grant, vacancy, value and register reference. Give each one a short local name and write it `entity:<local name>`; the prefix `entity:` is bound for you. Never use a blank node, and name an individual the same way every time you mention it.
2. Write one statement for each fact the text states. A statement is a small Turtle fragment (a few triples about the same fact) with the passages that say it: segment path, exact quote with its abbreviation stops, and the occurrence number where the quote repeats in the segment. Never give character offsets.
3. Every subject is an individual you create. Every predicate and every class is a term of the data model. A fact the data model cannot express is not forced into a nearer term: leave it out and name it in your answer as a gap, with its quote. Do not add facts that are only implied.
4. Write your statements into your draft file, one line each, a few at a time, and your prefixes once, on a prefixes line (`@prefix pet: <…> .`). Check the draft with `check_instance_data`. Where it names a line (a quote not found, a term outside the data model, a shapes violation), correct exactly that line and check again. Then submit the draft with `submit_instance_data` in this turn. Never invent a fact to satisfy a shape: if a shape asks for something the entry does not state, leave out the statements that need it and name them in your answer.
5. Answer briefly: how many individuals and statements you wrote, and every gap of the data model you found, each with its quote.
