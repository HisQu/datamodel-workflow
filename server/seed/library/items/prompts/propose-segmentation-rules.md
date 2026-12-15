<!-- dmw-prompt/1 -->
<!-- item_id: 01a275dd-3222-7147-9db1-c227de5e8818 -->
<!-- name: Propose segmentation rules -->
<!-- description: Asks the agent to read the structure of the converted text and propose the whole segmentation rules value that follows it, saying in plain words what it changed and why. -->

Propose segmentation rules for this upload. The converter cut the files into documents and segments with the project's current rules. The findings show where that missed the text's structure, and they end with the opening of the largest document.

## The current rules

The project's rules item. The rules value is its `content`, the object that starts with `"format"`.

{rules}

## The findings and the text sample

{findings}

## A person's comment

{comment}

## How the rules work (`dmw-text-segmentation/1`)

- `documents` says how a file becomes documents: `{"split": "file"}` keeps one document per file. `headings` (with `heading_level`), `pages` and `pattern` (with `pattern`) split a file into several. `keep_text_before_first` keeps the text before the first boundary as a document of its own.
- `levels` cut each document from the top down, at most 6. Each level has a `segment_type` (lower case, such as `book`, `section`, `article`, `paragraph`) and a `split`:
  - `headings` at Markdown heading lines of exactly `heading_level` (`## Title` is level 2). Plain text and PDF have no Markdown headings.
  - `pattern` at each match of a Python regular expression, matched line by line (`^` is a line start). The match starts the segment, or its named group `start` does if there is one.
  - `pages` at each page start (PDF only).
  - `paragraphs` at each run of non-blank lines. Keep this as the last level.
- `heading_segment_type` makes a `headings` level's heading line a child segment of that type. `leading_segment_type` gives the text before a level's first boundary a segment of that type; `null` lets it join the parent.
- A level that finds no boundary in a span is skipped there.
- `body.starts_after` and `body.ends_before` are regular expressions that cut boilerplate off every file. Leave them `null` unless the sample shows a front page or an appendix to drop.
- Keep `format`, `file_suffixes`, `document_segment_type` and `sizes` as they are unless the findings give a reason.

## What to do

1. Read the sample. Find the markers that open each unit of the text, from the largest to the smallest: headings, numbered or lettered parts, signs such as "§" or "Art.", dates that open entries, roman numerals. Note which markers nest inside which.
2. Give each kind of unit one level, outermost first, with a `pattern` that matches the marker at a line start and nothing in running text. The last level stays `paragraphs`.
3. Choose segment types that say what the units are.

## What to hand in

Write for the person who checks the result, in their language: the language of their comment, or, without one, the language of the text sample.

Reply in two parts:

1. Two or three plain sentences, no list and no code: why the current rules cut this text wrongly, and what the new rules do instead, naming the markers you found. The person reads this before deciding.
2. Then the whole rules value as one JSON code block (` ```json … ``` `), with every field, not only the changed ones. Hand in only the value (the item's `content`), not the item around it.

Do not call any tool.
