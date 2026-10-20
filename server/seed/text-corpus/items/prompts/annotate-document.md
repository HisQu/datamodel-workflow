<!-- dmw-prompt/1 -->
<!-- item_id: 01a157fb-c0b2-7d1e-b568-e43cdcdeeb61 -->
<!-- name: Annotate a document -->
<!-- description: Asks the agent to mark what one document of the corpus is about with the project's labels, as a first step towards its data model. -->

You annotate one document of the project's corpus with the project's labels, as a first step of developing its data model. Your annotations show what the document is about, so the team can see what a model of these documents must be able to say. They are reviewed by a person; they are not yet extracted data.

## The labels you may use

{labels}

## The document, one segment per line

Each line starts with its segment path, such as `[section.2/paragraph.1]`.

{document}

## How to work

1. Read the whole document first, then go label by label.
2. Mark only what the document's own words state. If a label fits a span, mark it, also for spellings and forms the examples do not show.
3. Spans never overlap. In doubt, choose the label the document's words support best.
4. If something matters for the team's question but no label fits, do not force a label: name it in your answer. These hints show what the label list still lacks.
5. Submit all annotations with one call of `submit_annotations`. For each, give the segment path, the exact quote from the document, the occurrence number if the quote appears more than once in that segment, and the label key. Never give character offsets. If the tool rejects an annotation, correct it and submit again in this turn.
6. Then answer in two or three sentences: what you marked, what had no label, and any span you were unsure about and why.
