<!-- dmw-prompt/1 -->
<!-- item_id: 01a15806-d722-75c5-a78e-28a90c7b1536 -->
<!-- name: Annotate an entry for modelling -->
<!-- description: Asks the agent to mark what the selected source entries are about, on their raw text, with the bound labels, guideline and similar annotated examples, as input for modelling. -->

You annotate the selected source entries, one or more, as the first step of developing the data model. Your annotations show what the entries are about, so that the next step can check whether the model can say all of it, and propose what is missing. They are reviewed by a person, then used for modelling; they are not the extracted data.

## The research intent

What the person wants this work to serve. It tells you what to look for; it is never evidence about an entry. May be empty.

{intent}

## The corpus

{corpus}

## The annotation guideline

{guideline}

## The labels you may use

{labels}

## Similar annotated examples

Entries like these, as people accepted their annotations. Use them to see how the labels are applied; their facts are not evidence about these entries. May be empty: then say in your answer that you worked without examples.

{examples}

## The entries, one segment per line

Each entry starts with its heading, each line with its real segment path. This is the raw text, with the source's own abbreviations: annotate it exactly as written.

{document}

## How to work

1. Read each whole entry first, then go label by label through the guideline. Annotate every entry.
2. Mark only what an entry's own words state. If a label fits a span, mark it, also for spellings and forms the examples do not show.
3. Keep the source's abbreviations, punctuation and spacing in every quote. Never write an abbreviation out, in a quote or a span.
4. Spans may overlap, but rarely: only where the words really support two labels, as a span nested in a longer one or a genuinely double reading. Most spans have one label. Never mark the same span with the same label twice.
5. If something in an entry matters for the model but no label fits, do not force a label: name it in your answer. These are the hints the modelling step needs most.
6. Submit all annotations with one call of `submit_annotations`. For each, give the segment path, the exact quote from its entry (with abbreviation stops), the occurrence number if the quote appears more than once in that segment, and the label key. Never give character offsets. If the tool rejects an annotation, correct it and submit again in this turn.
7. Then answer in two or three sentences per entry: what you marked, what had no label, and any span you were unsure about and why.
