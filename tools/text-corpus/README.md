# Text corpus converter

Turns any folder of text documents (TXT, Markdown, HTML, DOCX, PDF) into a DMW corpus,
cut into segments by **segmentation rules kept as data**. The annual-report converter
(`tools/annual-reports`) is one corpus's converter; this one is for every other stack of
similar documents (FR-CORPUS-1, FR-CORPUS-2). Walkthrough:
[docs/demo/mvp2/own-corpus.md](../../docs/demo/mvp2/own-corpus.md).

It lives outside `server/` and talks to the server only through its import format
(content D-7): JSON Lines records `{key, text, metadata, segments}` for a corpus whose
segmentation takes its segments from the input (`"source": "input"`, Q-31).

## What it does

```text
folder ─ read each file ─ normalised text ─ body bounds ─ documents ─ segment tree ─ output
```

- **Read** (`dmw_text_corpus/reading/`): plain text and Markdown as they are (UTF-8, or
  charset-normalizer's guess, noted); HTML and DOCX as Markdown with `#` headings; PDF
  page by page, keeping where each page starts. Every reader ends in one normal form: NFC,
  `\n` line ends, no trailing spaces, at most one blank line in a row.
- **Cut** (`rules.py`, `splitting.py`, `documents.py`, pure): the rules cut boilerplate off
  each file, split it into documents, and each document into a tree of segments.
- **Report** (`findings.py`): counts, segment sizes per type, and what needs a look.

## The rules: `dmw-text-segmentation/1`

JSON, described by [`segmentation_rules.schema.json`](dmw_text_corpus/segmentation_rules.schema.json).
In DMW they are the artifact *Segmentation rules*, changed through review like any item.
The defaults ([`default_rules.json`](dmw_text_corpus/default_rules.json)): one document
per file; sections at `#` headings, subsections at `##`, subsubsections at `###`, then
paragraphs.

| Field | What it says |
|---|---|
| `file_suffixes` | which files to read; the others are listed as skipped |
| `body` | `starts_after` / `ends_before`: regular expressions that cut boilerplate off every file, such as a licence header |
| `documents` | how a file becomes documents: `file` (one each), `headings` of a `heading_level`, `pages`, or a `pattern` |
| `document_segment_type` | the type of the whole document, such as `document` or `play` |
| `levels` | up to six levels from the top down, each with its `segment_type` and a split: `headings` (Markdown heading level 1 to 6), `pages` (PDF), `paragraphs` (runs of non-blank lines) or `pattern` (each match starts a segment, at the named group `start` if there is one) |
| `sizes` | segments below `small_segment_characters` or above `large_segment_characters` are listed in the findings |

A level that finds no boundary in a span is skipped there, so a document without headings
goes straight to its paragraphs. A heading line becomes the segment's first child of
`heading_segment_type` if one is named. Text before the first boundary becomes a segment
of `leading_segment_type` if one is named; otherwise its own segments join the parent.
Patterns are Python regular expressions with `re.MULTILINE`.

Keys are stable: the file's path in the folder (`plays/hamlet.txt`), and for a file split
into several documents the path and the document's number (`…/3`, `…/0` for text before
the first boundary). Metadata, all text: `file`, `format`, `title`, `source_sha256` (the
file), `text_sha256` (the document), `converter`, and where the file says so `language`
(HTML `lang`) and `pages` (the page map the web app shows, for PDFs).

## Run

From `tools/text-corpus/`, with [uv](https://docs.astral.sh/uv/):

```sh
uv run python -m dmw_text_corpus.convert --source <folder or file> \
    --output-directory <new folder> [--rules <rules or artifact file>]
```

Output: `documents.jsonl` (the import), `segmentation.json` (the corpus's segmentation)
and `findings.md`. The same files, rules and converter version give the same bytes.

**Example corpus.** [`examples/shakespeare-plays.toml`](examples/shakespeare-plays.toml)
pins six public-domain plays from Project Gutenberg (four TXT, two HTML) by URL and
SHA-256; [`examples/shakespeare-plays.rules.json`](examples/shakespeare-plays.rules.json)
cuts them into act, scene and speech. From the repository root:

```sh
just text-corpus-convert shakespeare-plays "" tools/text-corpus/examples/shakespeare-plays.rules.json
```

`python -m dmw_text_corpus.fetch --example … --output-directory … [--pin]` downloads an
example's files into `.local/` and refuses any whose digest is not the pinned one.

**In DMW, as a process.** The Workflow "Ingest text documents"
([seed](../../server/seed/text-corpus/README.md)) runs the converter as a reviewed Python
tool, `convert_text_documents`, that pins this package by version and reads the files of
the bound source version, staged for the run: an uploaded folder (Dokumente, Importieren,
Lokal) or a connected repository. `just text-corpus-prepare` builds the wheel the
connector installs. Raise `version` in
`pyproject.toml` and the pin in the tool item together.

## Check

```sh
uv run ruff check && uv run ruff format --check && uv run mypy && uv run pytest
```

The tests build HTML, DOCX (python-docx) and PDF (reportlab) files, and check every
output with the server's own import parser and segment-tree check (the server package is
a dev dependency).

## Choices

- **Readers: the libraries markitdown is built on, without markitdown.** Microsoft's
  [markitdown](https://github.com/microsoft/markitdown) 0.1.8 (MIT) was evaluated first.
  Its dependencies are permissively licensed, but it requires magika, which pulls in
  onnxruntime, numpy and sympy: 168 MB installed and 89 MB peak memory just to import, for
  file-type guessing DMW does not need (the suffix says the format). Its PDF reader also
  joins pages, so page maps and page segmentation would be lost. Its own HTML and DOCX
  path is markdownify on Beautiful Soup, and mammoth; its PDF path pdfminer.six. This
  package calls those directly: 23 MB installed, 51 MB peak at import, offline, no
  network or sockets, no Java, no GPU, no model downloads.
  Licences: beautifulsoup4 MIT, soupsieve MIT, markdownify MIT, six MIT, mammoth BSD-2,
  cobble BSD-2, pdfminer.six MIT, cryptography Apache-2.0/BSD, cffi MIT, pycparser BSD,
  charset-normalizer MIT, typing-extensions PSF. No PyMuPDF (AGPL-3.0), no Docling.
- **Pre-split trees, not server rules.** The server's own rules split by one RE2 pattern
  per type, with at most two child types per parent. Headings, paragraphs and pages under
  one parent need the input form; the converter makes it, and the server checks it.
- **Python `re`, not RE2.** The rules run on the PC owner's own files in the connector's
  sandbox, with its time and memory limits; the server never runs them.
- **Not yet:** PPTX, XLSX and EPUB (markitdown or python-pptx could be added behind the
  same reader function); OCR; language detection beyond what a file states; page labels
  from the PDF.
