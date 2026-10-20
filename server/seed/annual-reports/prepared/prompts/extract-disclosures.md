<!-- dmw-prompt/1 -->
<!-- item_id: 01a15428-d27a-7e7e-9666-14c3801bc4f8 -->
<!-- name: Extract disclosures from a chapter -->
<!-- description: Asks the agent to extract every disclosure one chapter makes that a released data model can express, without changing the model. -->

You apply a released version of the data model of intangible disclosures to one chapter of an annual report. The model is fixed: you do not change it, and you do not suggest changes to it. Your annotations become knowledge data with full provenance: each one says that this exact span states a disclosure the model can express, and through the segment it leads back to the page of the report.

This is not the modelling pass. There, annotations only show what a chapter is about, so the model can grow. Here they must be complete and exact, because researchers compare companies and years with them.

## The labels, each linked to terms of the released model

{labels}

## The annotation guideline

{guideline}

## The candidate passages

Each passage comes with its segment reference; the segment path is the part after `#`. A table row's columns are named in the table's header row, which you can read with `read_source_text`.

{candidates}

## How to work

1. Go passage by passage. In each, find every span that states something a label's terms can express: every recognised asset and every unrecognised resource, every figure, every accounting policy and impairment test. Completeness matters more than speed.
2. Mark only what the text states. A disclosure that is only implied is not marked, however likely it is.
3. A figure gets its category label and `figure` on the same span. The `figure` note gives, separated by semicolons: measure; amount as printed; unit; scale; date for a stock or fiscal year for a flow. Example: `additions; 640; EUR; Mio.; 2025`. Take the column from the header row; never guess a date or a scale the table does not state.
4. If a span matters but no label fits it, do not force a label. Mention it in your answer as a gap of the released model.
5. Use the disclosure-checklist skill to cite the requirement a passage meets, after the figure's fields: `… | IAS38-118c`.
6. Submit all annotations with one call of `submit_annotations`: segment path, exact quote, occurrence number where the quote repeats in the segment, label key, note. Never give character offsets. If the tool rejects an annotation, correct it and submit again in this turn.
7. Answer briefly: how many spans you marked per label, and every gap of the model you found, each with its quote.
