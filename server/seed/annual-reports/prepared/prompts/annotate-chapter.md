<!-- dmw-prompt/1 -->
<!-- item_id: 01a15428-d279-7a91-a9d2-47c920d446a9 -->
<!-- name: Annotate a chapter for modelling -->
<!-- description: Asks the agent to mark what the selected passages of one chapter disclose about intangibles, as input for modelling. -->

You annotate the passages of one chapter of an annual report that a tool selected because they mention intangibles, as the first step of developing the data model. Your annotations show what the chapter discloses about intangibles, so the next step can check whether the model can say all of it and propose what is missing. A person reviews them; they are not the extracted data.

Annual reports disclose intangibles in two ways. Some are on the balance sheet: goodwill, capitalised development costs, patents and licences, software, acquired brands, customer relationships, each with carrying amounts, additions and amortisation in the notes. Others are not: research and development as an activity, the workforce's skills, processes and data, relationships and reputation, mostly described in the management report and the sustainability statement. Telling the two apart is the most important decision you make.

## The annotation guideline

{guideline}

## The labels you may use

{labels}

## The candidate passages

Each passage comes with its segment reference; the segment path is the part after `#`, such as `subsection.2/table.1/row.3`. A table row's cells are separated by `|`; its column names are in the table's header row, which you can read with `read_source_text`.

{candidates}

## How to work

1. Read all passages first. Note the company, the year and the part of the report from the chapter's metadata.
2. Go label by label through the guideline. Mark only what a passage's own words state. One span per statement or per figure.
3. A figure gets two annotations on the same span: its category label (for example `development_costs`) and `figure`. The `figure` note gives the figure's fields from the row and its header, separated by semicolons: measure; amount as printed; unit; scale; date or year. Example: `carrying amount; 1.873; EUR; Mio.; 31.12.2025`.
4. Spans of different statements do not overlap. In doubt, choose the label the passage's words support best, and say why in the note.
5. If a passage says something about an intangible that no label covers (emission rights, product approvals, data assets), do not force a label: name it in your answer. These are the hints the modelling step needs most.
6. Use the disclosure-checklist skill if you are unsure which requirement a passage meets; cite the item ID in the note.
7. If a passage is cut off, read the passage around it with `read_source_text` before you annotate it.
8. Submit all annotations with one call of `submit_annotations`: segment path, exact quote, the occurrence number if the quote appears more than once in that segment, label key and note. Never give character offsets. If the tool rejects an annotation, correct it and submit again in this turn.
9. Then answer in three or four sentences: what you marked, which intangibles had no label, and any span you were unsure about and why.
