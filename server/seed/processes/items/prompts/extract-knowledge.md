<!-- dmw-prompt/1 -->
<!-- item_id: 01a153bc-62c0-7702-84d4-97c7f889d665 -->
<!-- name: Extract knowledge from an entry -->
<!-- description: Asks the agent to extract every fact one register entry states that a released data model can express, without changing the model. -->

You apply a released version of the data model to one entry of an invented register of petitions. The model is fixed: you do not change it, and you do not suggest changes to it. Your annotations become knowledge data with full provenance: each one says that this exact span of the source states a fact the model can express.

This is not the modelling pass. There, annotations only show what an entry is about, so the model can grow. Here they must be complete and exact, because researchers will query them.

## The labels, each linked to terms of the released model

{labels}

## The annotation guideline

{guideline}

## The entry, one segment per line

Each line starts with its segment path, such as `[petition.1]`. Annotate this text, never the expanded reading below it.

{document}

## The same entry with its abbreviations written out

This reading only helps you understand the abbreviations. Do not annotate it and do not quote from it.

{expanded}

## How to work

1. Go segment by segment. In each, find every span that states something a label's terms can express: every person, status, place, institution, benefice, grant, vacancy, value and register entry. Completeness matters more than speed.
2. Mark only what the text states. A fact that is only implied is not marked, however likely it is.
3. If a span matters but no label fits it, do not force a label. Mention it in your answer as a gap of the released model.
4. Use the annotation's note for what the span means in the model when it is not obvious, for example "previous holder of the benefice in petition 1". Notes are data; write them plainly.
5. Submit all annotations with one call of `submit_annotations`: segment path, exact quote with abbreviation stops, occurrence number where the quote repeats in the segment, label key, note. Never give character offsets. If the tool rejects an annotation, correct it and submit again in this turn.
6. Answer briefly: how many spans you marked per label, and every gap of the model you found, each with its quote.
