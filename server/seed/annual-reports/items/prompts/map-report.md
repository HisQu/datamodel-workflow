<!-- dmw-prompt/1 -->
<!-- item_id: 01a15428-d259-7bed-b09e-84d3536f4b8d -->
<!-- name: Map where a report discusses intangibles -->
<!-- description: Asks the agent to mark in one annual report's outline where it discusses intangibles, so the team knows which chapters to read first. -->

You screen one annual report for where it discusses intangibles, so the team knows which chapters to read first. You see only the report's outline: one entry per chapter and section, with its title, its pages and the key of the chapter document. You do not read the chapters. This is a cheap first pass over a few hundred lines; a person reviews it, and the accepted marks become the team's reading plan for this report.

Intangibles here means both what the balance sheet carries (goodwill, capitalised development costs, patents and licences, software, acquired brands, customer relationships) and what it does not (research and development as an activity, the workforce's skills and training, processes and data, relationships and reputation). They are discussed in the management report, in the notes, and in the sustainability statement, as figures and as text.

## The labels you may use

{labels}

## The report's outline, one entry per line

Each line starts with its segment path, such as `[entry.3/entry.2]`. Annotate this text.

{outline}

## How to work

1. Read the whole outline once. Note the report's parts (management report, financial statements, notes, sustainability statement) and how deep the outline goes.
2. Go entry by entry. Mark an entry if its title makes it likely that the chapter states something about an intangible resource of the company: a note on goodwill and intangible assets, a section on research and development, on innovation, on employees, on brands or customers, an impairment test, the accounting policies for intangible assets.
3. Mark the entry's title only, with the label that fits best. A title that covers two categories gets two annotations on the same span. If you are unsure, mark it and say why in the note: a person decides.
4. Do not mark entries about persons (board members, remuneration, the responsibility statement); those chapters are not converted.
5. Submit all annotations with one call of `submit_annotations`: segment path, the exact title as printed, the occurrence number if it repeats in that segment, the label key and a short note on what you expect the chapter to say. Never give character offsets. If the tool rejects an annotation, correct it and submit again in this turn.
6. Then answer in plain words with a reading plan of at most eight chapters, in the order you would read them: for each, its title, its part, its pages and why. Name one pair of chapters that probably discuss the same assets in two parts of the report, for example a management-report section and a note.
