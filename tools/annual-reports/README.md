# Annual-report corpus converter

Turns corporate annual reports (Geschäftsberichte, PDF, several hundred pages, German or
English, many tables) into a DMW corpus for the MVP 2 demo on intangible-asset
disclosures. Spec: [docs/mvp2/ingestion.md](../../docs/mvp2/ingestion.md) (IN-1 to IN-9);
demo reports: [Q-89](../../docs/open-questions.md#q-89--annual-reports-in-the-mvp-2-demo).

It lives outside `server/` (FR-CORPUS-1) and talks to the server only through its import
format (content D-6, D-7); only the dry run imports server code, to check the output with
the server's own functions. It follows [tools/rg](../rg/README.md).

## What it does

```text
reports.toml ─ fetch ─ PDFs (.local/) ─ read ─ lay out ─ plan documents ─ output
```

- **Read** (`dmw_ar/reading/`): pdfplumber reads each page into positioned words, which
  are grouped into lines, cells and columns, and the page is released before the next.
  The outline (with view positions) and page labels come from pdfminer's document,
  which pdfplumber has already opened. Behind the `PdfReader` port.
- **Lay out** (`dmw_ar/layout/`, pure): running headers and footers removed; tables found
  from aligned cells; bookmarks matched to their heading lines; headings from fonts where
  the outline is shallow; paragraphs, lists, footnotes, asides and table captions
  assembled in reading order, across column and page breaks.
- **Assemble** (`dmw_ar/assembly/`, pure): one document per chapter (outline level 2),
  part introductions, front matter, the size guard and the exclusions (IN-3, IN-8); the
  Markdown-like text (IN-4); the pre-split segment tree and the fallback tree (IN-5); the
  metadata with the page offset map (IN-6); one outline document per report.

## Files

```text
tools/annual-reports/
  reports.toml        the demo reports: URLs, pinned SHA-256, settings, exclusions, part rules
  dmw_ar/             the converter (reading/, layout/, assembly/, and the commands)
  tests/              fixtures/fabelwerk.py builds a fictional six-page report with
                      reportlab; golden/ holds its converted output, compared byte for byte
```

Output (the output directory must be new or empty):

```text
manifest.json                converter and PDF library versions; per report: source, counts,
                             findings by code and severity; size and SHA-256 of every file
segmentation.json            the fallback configuration (IN-5)
documents/<report id>.jsonl  import records {key, text, metadata}, the outline document first
segments/<report id>.jsonl   {key, segments, fallback_segments}, line by line with documents/
tables/<report id>.jsonl     {key, path, pdf_page, bbox, caption, rows, header_rows, strategy}
findings.jsonl               every finding, report by report
run-report.json              seconds and peak memory per report (not in the manifest)
```

Keys are `<report id>/<outline path>` (`bayer-2025-de/9.1`), `<report id>/0` for text
before the first bookmark, `<report id>/<n>.0` for a part's introduction, and
`<report id>/outline`. Segment types: `section` → `heading`, `subsection.N`,
`paragraph.N`, `list.N` → `item.N`, `table.N` → `caption`, `header.N`, `row.N`,
`footnote.N`, `aside.N`. The fallback, for a server without pre-split import:
`section` → `heading`, `block.N` → `row.N`.

## Run

From `tools/annual-reports/`, with [uv](https://docs.astral.sh/uv/):

```sh
uv sync
uv run python -m dmw_ar.fetch --output-directory ../../.local/annual-reports/pdf
uv run python -m dmw_ar.convert --pdf-directory ../../.local/annual-reports/pdf \
    --output-directory ../../.local/annual-reports/converted [--report sap-2025-de] [--pages 1-40]
uv run --project ../../server python -m dmw_ar.dry_run \
    --conversion-directory ../../.local/annual-reports/converted
uv run python -m dmw_ar.summary --conversion-directory ../../.local/annual-reports/converted
```

- `fetch` downloads each report once into `<report id>.pdf` and refuses a file whose
  SHA-256 is not the pinned one; `--pin` fills an empty `sha256` in reports.toml.
- The dry run runs the server's JSON Lines parser with its limits, the segmentation model
  and the segmenter on each report's import (one upsert per report), checks that the
  segmenter cuts exactly `fallback_segments`, and that every pre-split tree passes the
  checks IN-5 proposes for the server (M2-B1). `--server-configuration` names a local TOML
  file if the server's content limits differ. It imports no PDF code, so it also runs in
  the server's environment.
- `summary` prints, per report, the structure and a few passages about intangibles with
  their segment paths and pages. Its excerpts are quotations: local use only.

**In DMW, as a process.** The demo puts a report into the corpus with the Workflow "Ingest a
report" ([seed README](../../server/seed/annual-reports/README.md)): its tool item
`convert_annual_report` is a thin Python tool that pins this package (`dmw-annual-reports`,
by version) and calls `convert_report_files`, `write_import_records` and `findings_report`
(`dmw_ar/dmw_import.py`) on one PDF from the PC owner's workspace. The source list comes
from the reviewed artifact that `server/seed/annual-reports/repin.py` writes from
`reports.toml` (`reports_from_value`). Build the wheel the connector installs:

```sh
uv build --wheel --out-dir <the folder [tool_runtimes.python] find_links names>
```

Raise `version` in `pyproject.toml` and the pin in the tool item together.

## Check

```sh
uv run ruff check && uv run ruff format --check && uv run mypy && uv run pytest
uv run python -m tests.golden     # only when an output change is intended; review the diff
```

## Choices, and where they differ from the spec

- **PDF library:** pdfplumber 0.11 (MIT) on pdfminer.six (MIT), pinned in `uv.lock`
  because the output bytes depend on them. pypdfium2 (Apache-2.0/BSD-3) and Pillow
  (MIT-CMU) come with pdfplumber but are not used. No PyMuPDF (AGPL-3.0), no Docling
  (PyTorch and model weights, several GB), no Java. Installed size of the PDF stack about
  44 MB.
- **Outline and page labels from pdfminer**, not pypdfium2 (IN-2): pdfminer has already
  parsed the file, its destinations give the same view positions, and one parser keeps
  memory low. The `PdfReader` port allows another backend.
- **Tables from the layout**, not `find_tables` (IN-4): on the reports, pdfplumber's
  ruling-line strategy found only the number columns of half-ruled tables, or misplaced
  columns from cell rectangles. Tables are found from cells (words separated by wide gaps)
  with figures, and laid out in a column grid; tables of text from aligned second cells.
  `strategy` in `tables/` says `layout`.
- **Running headers:** a band line is furniture if it repeats on at least
  `repeat_minimum_pages` (3) pages in the same font size, not on 30 % of pages (IN-4):
  running headers often name the current part or section and repeat on fewer pages.
- **Columns** (IN-4): a gutter is a strip no more than two words cross, outside the top and
  bottom 7 % (navigation bars cross every column), with prose on one side, text starting
  right of it, and the rows left of it running up to it, as a column of text does and a
  table's label column does not (`reading/columns.py`). Mercedes-Benz's three-column
  pages need this; aside columns are those under 25 % of the page width.
- **Headings from fonts** only where the outline has fewer than three levels: the demo
  reports' outlines are deep enough, and font guesses add noise there.
- **Exclusions** (IN-8): the default patterns plus the demo reports' own titles (letters
  to shareholders, board, supervisory board report, "Organe der Gesellschaft", Bayer's
  note 34 on the board's pay). Titles and patterns are compared in Unicode NFC: Bayer's
  outline writes "ü" as "u" and a combining diaeresis (converter 1.1.0).
- **Segments file** also carries `fallback_segments`, which the dry run compares with the
  server's segmenter. **Run report:** times and memory are in `run-report.json`, not in
  the manifest, so the manifest stays byte-identical across runs.
- **Duplication:** `output.py` mirrors `tools/rg/dmw_rg/output.py`, and
  `process_memory.py` copies `tools/rg/dmw_rg/process_memory.py`. They should move into
  the shared package IN-7 proposes for the import client.

## Not yet

- **Upload** through an import client shared with `tools/rg` (IN-7, A5): `tools/rg`'s
  client would move into `tools/import-client/`. Until then the corpus can be imported
  with the server's JSON Lines import route, one report per `upsert`.
- Pre-split import once the server accepts `segments` (M2-B1); then the dry run should use
  the server's own tree check instead of its copy of the rules.
- Merging a table continued on the next page; OCR; ESEF tags; PDF internal links.
