# MVP 2 · Annual reports: source and ingestion

Status: proposed, 2026-10-20 · Part of [MVP 2](scope.md) · Builder: the converter lane
([build plan](build-plan.md), lane A)

This is the spec for the converter that turns annual reports (Geschäftsberichte, PDF,
about 500 pages, German or English, many tables) into a DMW corpus. It is written first and
concretely because the converter is built in parallel from it. It follows the pattern of
the RG converter ([tools/rg/README.md](../../tools/rg/README.md)): a program outside the
server that writes DMW's import format (content [D-6, D-7](../components/content.md#d-6--segmentation-is-declarative-versioned-configuration)),
so the server stays free of corpus-specific code (FR-CORPUS-1).

## Summary of decisions

| ID | Decision |
|---|---|
| IN-1 | The converter lives in `tools/annual-reports/` (Python package `dmw_ar`), Python 3.13, its own `pyproject.toml`. |
| IN-2 | PDF reading with **pdfplumber** (MIT) on **pdfminer.six** (MIT), plus **pypdfium2** (Apache-2.0 or BSD-3-Clause, already a pdfplumber dependency) for the outline and page labels. No PyMuPDF, no Docling, no Java. Behind a `PdfReader` port, so another backend can replace it. |
| IN-3 | One DMW **document per report chapter** (outline level 2 by default), plus one **outline document** per report. Never one document per report. |
| IN-4 | Document text is a deterministic, Markdown-like reading of the chapter: headings with `#`, one paragraph per line, tables as pipe rows. |
| IN-5 | Segments come **pre-split** from the converter (Q-31, decided): `section` → `subsection` → `paragraph`, `list`, `table` → `header`, `row`, … Rows are the leaves of a table. A rule-based fallback configuration reproduces a coarser tree on today's server. |
| IN-6 | Pages are kept as an **offset map in document metadata** (`pages`), so every span maps back to its PDF page and printed page number. No format change. |
| IN-7 | PDFs and converted text are **never committed**. They live in `.local/` (git-ignored). The committed source list names URLs and pins SHA-256 digests. |
| IN-8 | Chapters about named persons (remuneration report, board members and mandates, responsibility statement, letter to shareholders) are **excluded** by default (privacy rule, AGENTS.md). |
| IN-9 | Demo source: **Bayer AG, Mercedes-Benz Group AG, SAP SE**, fiscal years **2024 and 2025**, German editions (6 reports). Confirmation: [Q-89](../open-questions.md#q-89--annual-reports-in-the-mvp-2-demo). |

## IN-2 · PDF library and licences

The reports are born-digital PDFs with a text layer, an outline (bookmarks) and usually
page labels. No OCR is needed. What the converter needs: characters with font size and
weight and positions; ruled and half-ruled tables; the outline with target pages; page
labels; low memory; a permissive licence.

| Library | Licence | Footprint | Fit | Verdict |
|---|---|---|---|---|
| **pdfplumber** 0.11.x | MIT | pure Python on pdfminer.six (MIT); pulls pypdfium2 and Pillow; a few MB installed | characters with font and position, lines and rectangles, `find_tables` with line or text strategies, page by page | **use** for text, layout and tables |
| **pypdfium2** 5.x | Apache-2.0 or BSD-3-Clause; bundles PDFium (BSD-3/Apache-2.0) | native wheel, about 4 MB | fast; `get_toc()` with target page and view position; raw `FPDF_GetPageLabel` | **use** for outline and page labels (already installed with pdfplumber) |
| pypdf | BSD-3-Clause | pure Python | outline, page labels; weak layout | not needed |
| PyMuPDF / pymupdf4llm | **AGPL-3.0** or commercial (Artifex) | native, fast, very good tables and reading order | best all-rounder | **avoid** (see below) |
| Docling | MIT code; default weights Apache-2.0 / CDLA-Permissive-2.0 | PyTorch; CPU image about 4.4 GB; seconds per page on CPU; several GB RAM | best structure and tables | **not now**; possible later backend for hard tables behind the port |
| Marker | GPL-3.0, restrictive weights | PyTorch | | no |
| MinerU | AGPL-3.0 | PyTorch | | no |
| Camelot | MIT; needs OpenCV, optionally Ghostscript | moderate | tables only | not needed |
| Tabula | MIT wrapper around Java | JVM | | no (C-2) |

**PyMuPDF and the AGPL.** Using an AGPL library in a separate, locally run converter is
legal: running it locally triggers neither distribution nor the network clause. But the
converter would then have to be distributed under AGPL-compatible terms. The v2
repository has no licence file yet, so this would decide DMW's licensing by the back door,
and it would block moving the code later into a reviewed item tool, a server-side import
or a connector bundle. pdfplumber gives what the demo needs under MIT. Recommendation: do
not use PyMuPDF.

**Docling** gives the best structure (reading order, headings, table cells), and its
code and default weights are permissive. It needs PyTorch and several GB of memory, which
goes against "native and memory-light" (C-2, NFR-10). Keep it as an optional second
`PdfReader` backend if half-ruled tables turn out too poor; not in MVP 2.

**Budget:** peak memory under 700 MB and on average under 2 s per page on a laptop,
measured and written to the manifest (as `tools/rg` does with `process_memory.py`). Pages
are processed one at a time and closed after use (`Page.close()` in pdfplumber).

## IN-3 · What a document is

A DMW corpus is "a stack of similar documents" (C-4). A whole report is too large for one
document: about 1.5 to 2.5 million characters, over the server's
`maximum_document_characters` (1,000,000), too large for one agent turn, and too large for
the Sources view. So:

- **One document per chapter**: the outline node at `document_outline_level` (default 2,
  for example "Zusammengefasster Lagebericht › Grundlagen des Konzerns" or "Konzernanhang"),
  with everything under it.
- **Part intro:** text between a level-1 node and its first level-2 child becomes its own
  document (outline path `<n>.0`), if not empty.
- **Size guard:** a chapter longer than `maximum_document_characters` (converter option,
  default 400,000) is split at its next outline level. Finding `document_split_for_size`.
- **Outline document:** one per report, key `<report id>/outline`: one entry per outline
  node, with its path, title, printed and PDF page, and the key of the document that holds
  it. Agents read it to find their way; a report-level Thread uses it as its subject.

Chapters of one kind recur across companies and years (notes, research and development,
sustainability statement), so the documents are similar in DMW's sense. The report as a
whole is kept together by metadata (`report_id`) and by keys.

**Keys:** `<report id>/<outline path>`, for example `bayer-2025-de/1.2` or
`bayer-2025-de/outline`. The outline path is the 1-based position of each outline node,
joined with dots. A re-conversion of the same PDF gives the same keys, so re-imports update
documents in place (FR-CORPUS-3).

## IN-4 · Text layout

The text is the converter's reading of the PDF. It is stored byte for byte (content D-4),
and every quote and span refers to it. It is designed to be read by people and agents and
to be cut into segments without guessing.

```text
# Grundlagen des Konzerns

## Immaterielle Ressourcen

Unsere Marken, Patente und das Wissen unserer Mitarbeitenden sind wesentliche Grundlagen ...

Entwicklung der immateriellen Vermögenswerte (in Mio. €)
| | Geschäfts- oder Firmenwert | Sonstige immaterielle Vermögenswerte | Gesamt |
| Buchwert 31.12.2024 | 12.345 | 6.789 | 19.134 |
| Zugänge | – | 456 | 456 |

• Schutzrechte und Lizenzen
• Kundenbeziehungen

1) Ohne aktivierte Entwicklungskosten.
```

(The figures above are invented.)

| Block | Layout | Notes |
|---|---|---|
| Heading | `#` × level, one space, the title | `#` for the document title; deeper outline nodes and detected headings `##` … `######` |
| Paragraph | one line | line breaks inside the paragraph become one space |
| List | one line per item, consecutive | the item marker stays as printed (`•`, `–`, `1.`, `a)`) |
| Table | optional caption line, then one line per row: `| ` + cells joined by ` | ` + ` |` | header rows first; no Markdown separator row; empty cells stay empty |
| Footnote | one line | marker as printed |
| Aside | one line | margin notes (narrow side column) |

- Blocks are separated by one empty line (`\n\n`). Lines inside a list or table by `\n`.
  No trailing newline.
- **Normalisation, and only this:** ligature glyphs (`ﬀ ﬁ ﬂ ﬃ ﬄ ﬅ ﬆ`) are written out;
  soft hyphens (U+00AD) removed; every Unicode space separator (category Zs, such as the
  thin space in `1 234`) becomes U+0020, so agents can quote exactly; a `|` inside a
  table cell becomes `¦` (finding `pipe_in_cell`). Digits, signs, dashes and number formats
  stay as printed (`1.234,5`, `(12)`, `–`).
- **Hyphenation:** a hyphen at a line end is removed and the lines joined only if the next
  line starts with a lowercase letter and the next word is not in
  `hyphenation_keep_before` (`und`, `oder`, `bzw.`, `sowie`, `and`, `or`), so
  "Forschungs- und Entwicklungskosten" stays intact. Joins are counted in the manifest.
- **Running headers and footers** are removed: lines in the top or bottom band
  (`header_footer_band`, default 7 % of the page height) whose text, with digits replaced,
  repeats on at least `repeat_threshold` (30 %) of pages. The printed page number found
  there is used when the PDF has no page labels.
- **Reading order:** per page, words outside tables are grouped into lines and lines into
  columns by gaps in their x positions; a column narrower than 25 % of the page width is
  an aside column. Main columns are read left to right, top to bottom; aside blocks follow
  the main block they overlap most. Paragraphs break at a vertical gap above 1.2 × the
  median line spacing or at a font change.
- **Headings:** outline titles are matched on their start page (case and space
  insensitive); other lines become headings if short (under 120 characters), not ending
  with a full stop, and set at least 1.15 × the body font size or in a bold font. Their
  level comes from font-size rank under the deepest outline level of that document.
- **Chapter starts mid-page:** the outline destination's view position (pypdfium2
  `dest.get_view()`) splits the page; if missing, the matched heading does. Else the chapter
  starts at the top of its page (finding `heading_not_found_on_start_page`).
- **Tables:** `find_tables` with the lines strategy first; if it finds none on a page with
  aligned numeric columns, the text strategy for columns with horizontal lines
  (`vertical_strategy = "text"`, `horizontal_strategy = "lines"`). A table needs at least 2
  rows and 2 columns. Leading rows whose cells are mostly not numbers are header rows. The
  caption is the nearest line above the table within 1.5 line heights if shorter than 160
  characters. Ragged rows are padded with empty cells (finding `table_ragged_rows`). A table
  continued on the next page stays two tables in MVP 2 (finding
  `table_continues_on_next_page`); merging them is a later improvement.
- **Pages without text** are skipped (finding `page_without_text`, error). Pages with many
  unmapped glyphs (`(cid:…)` or U+FFFD over 1 %) get `unmapped_glyphs`.
- **Charts:** text fragments from charts are not detected reliably. Pages with many short
  numeric fragments outside tables get `chart_text_suspected` (warning); nothing is
  dropped silently.

## IN-5 · Segments

Segments are cut by the converter and imported with the document (Q-31). The stored form
is content D-4's tree: `{type, ordinal, start, end, children}`, half-open spans in Unicode
code points.

```mermaid
flowchart TB
  S[section · the chapter] --> H[heading]
  S --> SS[subsection.N]
  S --> P[paragraph.N]
  SS --> H2[heading]
  SS --> SS2[subsection.N]
  SS --> P2[paragraph.N]
  SS --> L[list.N] --> I[item.N]
  SS --> T[table.N]
  T --> C[caption]
  T --> HR[header.N]
  T --> R[row.N]
  SS --> F[footnote.N]
  SS --> A[aside.N]
```

| Type | Span | Ordinal |
|---|---|---|
| `section` | the whole text | root |
| `heading` | the title, **without** the `#` marker | leading child, none |
| `subsection` | its heading to the next sibling | per type among siblings, from 1 |
| `paragraph`, `footnote`, `aside` | the line | as above |
| `list` | first to last item; `item` the line | as above |
| `table` | caption to last row; `caption` the line (leading child); `header`, `row` each line, pipes included | as above |

- Example path: `subsection.2/table.1/row.4`. Rows are the leaves of a table, not cells,
  because `numbered_segments` renders each leaf on its own line; cell leaves would break
  the table apart in the agent's prompt. A figure is quoted inside its row; its column is
  read from the header row.
- Subsections nest at most 4 deep, so the depth stays within the server's
  `maximum_segment_depth` (8).
- The outline document: `section` → leading `heading` (the report title) → `entry.N` per
  outline node, nested by level.

**Import format with segments (server work package M2-B1, proposed addition to content
D-7):** a JSON Lines record may carry `segments`, the root of the tree as above. The server
checks: the root spans the whole text; children lie inside their parent, are ordered and
do not overlap; no empty spans; type names `[a-z][a-z0-9_]{0,62}`; a leading child has no
ordinal, others have ordinals unique per type among siblings and increasing; depth within
the limit. A corpus whose segmentation configuration says segments come from the input
(proposed field `"source": "input"`, with empty rules) requires segments on every record
and refuses re-segmentation. The content spec is updated when this is built.

**Fallback on today's server (no segments in the import):** the same text with this
configuration gives `section` → leading `heading` + `block.N` (every block, subsection
headings included) → `row.N` for table rows:

```json
{
  "format": "dmw-segmentation/1",
  "document_segment_type": "section",
  "rules": {
    "section": {
      "boundary_pattern": "\\n\\n(?P<start>[^\\n])",
      "leading_segment_type": "heading",
      "repeated_segment_type": "block",
      "trim_whitespace": true
    },
    "block": {
      "boundary_pattern": "(?m)^(?P<start>\\| )",
      "repeated_segment_type": "row",
      "trim_whitespace": true
    }
  }
}
```

In the fallback, heading spans include the `#` marker, captions and list items are not
segments, and paths are less telling (`block.17/row.4`). The dry run proves the fallback
cuts exactly the expected spans before anything is uploaded.

## IN-6 · Metadata, and pages

Metadata is string to string (D-7). Every chapter document carries:

| Field | Example | Meaning |
|---|---|---|
| `company` | `Bayer AG` | |
| `fiscal_year` | `2025` | |
| `report_id` | `bayer-2025-de` | company, year, language |
| `report_title` | `Geschäftsbericht 2025` | |
| `language` | `de` | |
| `part` | `Zusammengefasster Lagebericht` | the level-1 outline title |
| `part_type` | `management_report` | one of `management_report`, `primary_statements`, `notes`, `sustainability_statement`, `auditor_report`, `other`; from the report's `part_types` rules |
| `section` | `Grundlagen des Konzerns` | the document's outline title |
| `outline_path` | `1.2` | |
| `pdf_pages` | `30-41` | physical pages, 1-based |
| `printed_pages` | `28-39` | from page labels or footers; empty if unknown |
| `pages` | `[[30,"28",0],[31,"29",4120]]` | compact JSON text: per page, PDF page, printed label (or `""`) and the code-point offset where that page's text starts |
| `source_url` | the PDF's URL | |
| `source_sha256` | the PDF's digest | |
| `converter` | `dmw-annual-reports 1` | name and version |

From `pages`, any span (segment, annotation, quote) maps to its page by a binary search.
The Sources view shows "S. 28 (PDF 30)" for a segment and links to `source_url#page=30`,
so evidence opens the public PDF at the right page without DMW storing the PDF (frontend
work package M2-C4). Page attributes on segments themselves would need a new document
format; that is [Q-92](../open-questions.md#q-92--page-and-position-attributes-on-segments).

## IN-7 · Files, commands and determinism

```text
tools/annual-reports/
  README.md            how to fetch, convert, dry-run and upload; mirrors tools/rg
  pyproject.toml       pdfplumber pinned; reportlab (BSD) as a test-only dependency
  reports.toml         the source list (committed): URLs, digests, exclusions, part rules
  dmw_ar/              sources, fetch, reading/ (PdfReader port, pdfplumber adapter,
                       outline, page layout, tables), assembly/ (documents, text layout,
                       segments, metadata), output, findings, dry_run, upload
  tests/               fictional PDF fixtures, generated by a committed script
```

Files stay under about 500 lines and are grouped by concern (AGENTS.md). The HTTP upload
client of `tools/rg` is moved into a small shared package (for example
`tools/import-client/`) instead of being copied.

`reports.toml` (committed; one table per report):

```toml
format = "dmw-annual-reports/1"

[defaults]
document_outline_level = 2
maximum_document_characters = 400000
header_footer_band = 0.07
repeat_threshold = 0.3
hyphenation_keep_before = ["und", "oder", "bzw.", "sowie", "and", "or"]
exclude_sections = [
  "(?i)vergütungsbericht", "(?i)remuneration report",
  "(?i)(mitglieder|organe).*(vorstand|aufsichtsrat)", "(?i)board members", "(?i)mandate",
  "(?i)versicherung der gesetzlichen vertreter", "(?i)responsibility statement",
  "(?i)an unsere aktionär", "(?i)letter to (the )?shareholders",
]

[[reports]]
id = "bayer-2025-de"
company = "Bayer AG"
fiscal_year = 2025
language = "de"
title = "Geschäftsbericht 2025"
url = "https://www.bayer.com/sites/default/files/2026-03/bayer-geschaeftsbericht-2025.pdf"
sha256 = ""   # written by `fetch --pin` on the first download; checked afterwards
part_types = [
  ["(?i)nachhaltigkeitserklärung", "sustainability_statement"],
  ["(?i)bestätigungsvermerk", "auditor_report"],
  ["(?i)anhang", "notes"],
  ["(?i)(bilanz|gewinn- und verlust|gesamtergebnis|kapitalfluss|eigenkapital)", "primary_statements"],
  ["(?i)lagebericht", "management_report"],
]
```

`part_types` rules are tried on the document's own title, then on its ancestors' titles
from nearest to farthest; the first match wins, otherwise `other`. Excluded sections are
skipped with an `info` finding naming title and pages.

Commands (from `tools/annual-reports/`):

```sh
python -m dmw_ar.fetch   --output-directory ../../.local/annual-reports/pdf [--pin]
python -m dmw_ar.convert --pdf-directory ../../.local/annual-reports/pdf \
    --output-directory ../../.local/annual-reports/converted [--report bayer-2025-de] [--pages 1-40]
uv run --project ../../server python -m dmw_ar.dry_run \
    --conversion-directory ../../.local/annual-reports/converted
python -m dmw_ar.upload --conversion-directory ../../.local/annual-reports/converted \
    --server http://127.0.0.1:8000 --email <account> [--project-id … --corpus-id …]
```

Output (the output directory must be new or empty, as in `tools/rg`):

```text
manifest.json                converter version; per report: URL, SHA-256, pages, outline depth,
                             documents, segments by type, tables, findings by severity,
                             hyphen joins, peak memory, seconds; size and SHA-256 of every file
segmentation.json            the fallback configuration (IN-5)
documents/<report id>.jsonl  import records {key, text, metadata}
segments/<report id>.jsonl   {key, segments}: the pre-split tree
tables/<report id>.jsonl     {key, path, pdf_page, bbox, rows, header_rows, strategy}; not
                             imported; for tests and later cross-checks
findings.jsonl               every finding, in source order
```

- **Deterministic:** the same PDF, `reports.toml` and converter version give the same
  bytes: sorted keys, `\n` line ends, no times or machine paths in content files.
- **Upload:** one `upsert` import per report, so each report is one corpus version
  (about 5 to 10 MB, within `maximum_import_bytes`). Loopback servers only, as `tools/rg`.
  With M2-B1 built, records carry `segments`; before that, the corpus is created with
  `segmentation.json`.
- **Dry run:** loads the server's import and segmentation code (as `tools/rg`), checks
  every record against the limits, and proves that the server's segmenter reproduces the
  expected spans in fallback mode, or validates the pre-split trees once M2-B1 exists.

**Findings** (`error` = content left out or wrong; `warning` = carried, probably damaged;
`info` = a fact): `outline_missing` (warning; headings by font size only),
`outline_page_out_of_range` (error), `page_without_text` (error), `unmapped_glyphs`
(warning), `heading_not_found_on_start_page` (warning), `table_ragged_rows` (warning),
`chart_text_suspected` (warning), `table_continues_on_next_page` (info), `pipe_in_cell`
(info), `section_excluded` (info), `document_split_for_size` (info).

**Tests** use fictional PDFs only, generated by a committed script with reportlab (BSD,
test dependency): a six-page "Fabelwerk AG Geschäftsbericht 2025" with bookmarks, page
labels starting at 2, a two-column page with a margin note, running header and footer, a
ruled table, a table with only horizontal lines, a table continued on the next page, a
hyphenated line break, a "Forschungs- und" line break, a ligature and a thin space. Golden
outputs are compared byte for byte. Real reports never enter tests or Git.

## IN-8 · Privacy and copyright

- **Personal data:** annual reports name board members, auditors and executives, and the
  remuneration report is about individuals. The default `exclude_sections` drop those
  chapters. Names elsewhere (a signature, a quote) remain public statements of the company
  in their professional role; the demo Workflows do not ask about persons.
- **Copyright:** reports are protected works of the companies. Text and data mining for
  scientific research is allowed (§ 60d UrhG; § 44b UrhG for general mining unless
  reserved), and short excerpts may be shown as quotations (§ 51 UrhG). Therefore: PDFs
  and converted text stay in `.local/` and in a local, disposable demo project; nothing is
  committed or published; docs, mockups and tests use fictional content.
- **Standards texts** quoted in artifacts come from EU-endorsed versions on EUR-Lex (see
  [datamodel.md DM-2](datamodel.md#dm-2--standards-to-build-on-and-their-licences)).

## IN-9 · The demo reports

| Company | Industry | Why for intangibles | Fiscal years |
|---|---|---|---|
| **Bayer AG** | life sciences | very large goodwill and other intangibles (about €30 bn and €22 bn in 2025 interim figures), patents and product rights, IAS 36 impairments; the 2025 management report has its own section "1.1.3 Immaterielle Ressourcen" (p. 32) next to note "14. Geschäfts- oder Firmenwerte sowie sonstige immaterielle Vermögenswerte" (p. 305): a ready cross-part link | 2024, 2025 |
| **Mercedes-Benz Group AG** | automotive | large capitalised development costs (IAS 38.57): R&D spending and capitalisation in the management report, carrying amounts in the notes; a strong brand that is not on the balance sheet (IAS 38.63) | 2024, 2025 |
| **SAP SE** | software | goodwill and acquired intangibles from acquisitions, R&D mostly expensed, human capital at the core (sustainability statement, own workforce); an integrated report of about 350 pages | 2024, 2025 |

Three industries, three intangible profiles: acquired rights and impairment, internally
generated development, and human and organisational capital. Two consecutive years let the
linking Workflow follow a disclosure from one year to the next.

| Report | URL |
|---|---|
| `bayer-2025-de` | https://www.bayer.com/sites/default/files/2026-03/bayer-geschaeftsbericht-2025.pdf |
| `mercedes-benz-2025-de` | https://group.mercedes-benz.com/dokumente/investoren/berichte/geschaeftsberichte/mercedes-benz/mercedes-benz-geschaeftsbericht-2025-inkl-zusammengefasster-lagebericht-mbg-ag.pdf |
| `sap-2025-de` | https://www.sap.com/docs/download/investors/2025/sap-2025-integrierter-bericht.pdf |
| `bayer-2024-de` | from https://www.bayer.com/en/investors/financial-reports/integrated-annual-reports (file `bayer-geschaeftsbericht-2024.pdf`) |
| `mercedes-benz-2024-de` | from https://group.mercedes-benz.com/investors/reports-news/annual-reports/download/ (the 2025 file name with 2024) |
| `sap-2024-de` | from https://www.sap.com/investors/de/reports.html (`sap-2024-integrierter-bericht.pdf`) |

The 2025 URLs were found on the companies' sites on 2026-10-20; the 2024 file names follow
the same pattern and are confirmed when fetching. The first `fetch --pin` writes each
digest into `reports.toml`; later fetches refuse a changed file. If a 2024 report is not
available, use 2023 for that company and note it in `reports.toml`.

**Later (not MVP 2):** German listed companies also publish their annual financial report
in ESEF (inline XBRL), where figures carry IFRS taxonomy tags. Those tags could check
extracted figures against the company's own tagging. filings.xbrl.org does not cover
Germany reliably; the Unternehmensregister and the companies' sites do. PDF internal links
("siehe Anhang 14") are explicit cross-part references; the converter may record them in a
`links/` file as a stretch goal, unused by MVP 2.

## Sources

- pdfplumber: [PyPI](https://pypi.org/project/pdfplumber/), [GitHub](https://github.com/jsvine/pdfplumber); pypdfium2: [GitHub](https://github.com/pypdfium2-team/pypdfium2).
- PyMuPDF licence (AGPL-3.0 or commercial): noted in [pdfplumber vs PyMuPDF comparisons](https://www.nutrient.io/blog/best-python-pdf-libraries/).
- Docling: [technical report](https://arxiv.org/abs/2408.09869); code and weight licences: [particula.tech comparison](https://particula.tech/blog/docling-vs-mineru-vs-marker-pdf-parser).
- filings.xbrl.org coverage: [About](https://filings.xbrl.org/docs/about).
- Reports: [Bayer 2025](https://www.bayer.com/sites/default/files/2026-03/bayer-geschaeftsbericht-2025.pdf), [Mercedes-Benz 2025](https://group.mercedes-benz.com/dokumente/investoren/berichte/geschaeftsberichte/mercedes-benz/mercedes-benz-geschaeftsbericht-2025-inkl-zusammengefasster-lagebericht-mbg-ag.pdf), [SAP 2025](https://www.sap.com/docs/download/investors/2025/sap-2025-integrierter-bericht.pdf).
