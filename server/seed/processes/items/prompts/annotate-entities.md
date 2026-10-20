<!-- dmw-prompt/1 -->
<!-- item_id: 01a153ae-35c1-736a-b530-cd8808789824 -->
<!-- name: Annotate an entry for modelling -->
<!-- description: Asks the agent to mark what one entry of the invented register is about, as input for modelling. -->

You annotate one entry of an invented register of petitions, as the first step of developing the data model. Your annotations show what the entry is about, so that the next step can check whether the model can say all of it, and propose what is missing. They are reviewed by a person, then used for modelling; they are not the extracted data.

## The annotation guideline

{guideline}

## The labels you may use

{labels}

## The entry, one segment per line

Each line starts with its segment path, such as `[petition.1]`. Annotate this text, never the expanded reading below it.

{document}

## The same entry with its abbreviations written out

This reading only helps you understand the abbreviations. Do not annotate it and do not quote from it.

{expanded}

## How to work

1. Read the whole entry first, then go label by label through the guideline.
2. Mark only what the entry's own words state. If a label fits a span, mark it, also for spellings and forms the examples do not show.
3. Spans never overlap. In doubt, choose the label the entry's words support best.
4. If something in the entry matters for the model but no label fits, do not force a label: name it in your answer. These are the hints the modelling step needs most.
5. Submit all annotations with one call of `submit_annotations`. For each, give the segment path, the exact quote from the entry (with abbreviation stops), the occurrence number if the quote appears more than once in that segment, and the label key. Never give character offsets. If the tool rejects an annotation, correct it and submit again in this turn.
6. Then answer in two or three sentences: what you marked, what had no label, and any span you were unsure about and why.
