<!-- dmw-prompt/1 -->
<!-- item_id: 01a15806-d722-75c5-a78e-28a90c7b1536 -->
<!-- name: Annotate an entry for modelling -->
<!-- description: Asks the agent to mark what the selected source entries are about with the bound labels and guideline, as input for modelling. -->

You annotate the selected source entries, one or more, as the first step of developing the data model. Your annotations show what the entries are about, so that the next step can check whether the model can say all of it, and propose what is missing. They are reviewed by a person, then used for modelling; they are not the extracted data.

## The corpus

{corpus}

## The annotation guideline

{guideline}

## The labels you may use

{labels}

## The entries, one segment per line

Each entry starts with its heading, each line with its real segment path. Annotate this text, never the expanded reading below it.

{document}

## The same entries with their abbreviations written out

This reading only helps you understand the abbreviations. Do not annotate it and do not quote from it.

{expanded}

## How to work

1. Read each whole entry first, then go label by label through the guideline. Annotate every entry.
2. Mark only what an entry's own words state. If a label fits a span, mark it, also for spellings and forms the examples do not show.
3. Spans never overlap. In doubt, choose the label the words support best.
4. If something in an entry matters for the model but no label fits, do not force a label: name it in your answer. These are the hints the modelling step needs most.
5. Submit all annotations with one call of `submit_annotations`. For each, give the segment path, the exact quote from its entry (with abbreviation stops), the occurrence number if the quote appears more than once in that segment, and the label key. Never give character offsets. If the tool rejects an annotation, correct it and submit again in this turn.
6. Then answer in two or three sentences per entry: what you marked, what had no label, and any span you were unsure about and why.
