# Bring your own text corpus

The annual reports are one example. DMW takes **any** stack of similar text documents:
letters, plays, laws, minutes, interviews, articles. You bring a folder of files; DMW cuts
them by rules you can read and change, and the team annotates and models them with the
same generic steps. No code is written for a new corpus (FR-CORPUS-1, FR-CORPUS-2).

Formats: `.txt`, `.md`, `.html`, `.docx`, `.pdf` (with a text layer; scans need OCR first).

Prerequisite: DMW set up and running as in the [runbook](RUNBOOK.md), steps 1 to 11
(`just configure-local`, server, web app, paired connector). Lesson 1 of the
[guide](../../../frontend/public/guide/lesson-1.html) shows steps 5 to 8 in the browser,
with a corpus imported through **Sources → Import documents**.

## Ten steps

1. **Put your files in one folder**, such as `C:\corpora\letters`. Subfolders are fine;
   each file becomes one document unless the rules split it.
2. **`just text-corpus-prepare C:\corpora\letters`**: builds the converter's wheel and
   copies the folder into the connector's workspace. It prints the path to give in step 5
   (`text-corpus/letters`) and the permission profile to choose (`text-corpus`).
   Restart `just connector-run` if it runs.
3. **`just seed-text-corpus <your email>`**: loads the project **DMW library** first,
   which holds the Workflow "Ingest text documents", then project **texts**, which pins
   it, with the empty corpus "Text documents", the Workflow "Annotate a document", the
   artifact *Segmentation rules* that its bindings give the library's Workflow, and the
   label list *Corpus labels*. A second project: `just seed-text-corpus <email> letters`.
4. **Check the segmentation rules** (Items → Artifacts → *Segmentation rules*). The
   defaults cut at Markdown headings (`#`, `##`, `###`, which HTML and DOCX headings
   become) and then into paragraphs. If your documents mark their parts differently,
   propose a new version in a change set and merge it; see "Rules for other structures".
5. **Run "Ingest text documents"** on the corpus: New Thread → the Workflow → **Go
   live…** with the profile `text-corpus` → in *Choose the documents* type the path from
   step 2.
6. **Check the findings, then merge.** The converter reports how many files became
   documents, the segment types with their smallest, median and largest sizes, and every
   file it skipped or could not read. Choose *ready*; a curator of the corpus opens the
   import from the Thread and merges it. The documents appear under Sources, with their
   segment tree.
7. **Make the label list yours.** *Corpus labels* starts with one label (`person`). Open
   Library → Label lists → *Corpus labels* → **Edit**. Set each label's
   key, display name, description and guidelines; add examples or ontology-term IRIs if
   useful. Add, remove or reorder labels. Wait for the server's checks, add the draft to
   a change set, then review and merge it under Reviews. **New label list** in the same
   Library tab starts a list from scratch.
8. **Annotate**: open a document in Sources, **Start a Thread with this document**,
   choose "Annotate a document", go live with an agent (Claude Code or Codex). The agent
   marks the document; you review the marks; the annotations are proposed as a change
   set. The step reads the whole document, up to about 24,000 tokens (some 90,000
   characters). To annotate one scene: start the Workflow on a segment, using
   **Start a Workflow on this segment** in its detail view.
9. **Draft the data model** from what the annotations show. The text-corpus starter has
   no modelling Workflow yet; load MVP 1's (`just seed-mvp1`) or the annual-reports
   seed's "Start the data model" into the same server to see how it is built, and adapt
   its prompt to your domain through a change set ("Improve this process").
10. **Repeat** with more files: run "Ingest text documents" again. Documents keep their
    keys (the file's path), so unchanged files stay unchanged and changed ones get a new
    version (FR-CORPUS-3).

## Rules for other structures

The rules are JSON (`dmw-text-segmentation/1`, schema and reference in
[tools/text-corpus](../../../tools/text-corpus/README.md#the-rules-dmw-text-segmentation1)).
Four ways to split, for documents and for each level:

| Split | Cuts at | For example |
|---|---|---|
| `headings` | Markdown headings of one level | HTML and DOCX chapters, Markdown notes |
| `pages` | each PDF page | page-based sources, forms |
| `paragraphs` | each run of non-blank lines | speeches, letters, minutes |
| `pattern` | each match of a regular expression | numbered entries (`^\d+\. `, the RG's regests), `ACT I`, `Article 5` |

`body` cuts boilerplate off every file (a licence header, a footer). `documents` can split
one file into many documents, such as a register with one entry per document. The plays
of the proof run below use:

```json
"body": {"starts_after": "^\\*\\*\\* START OF TH(?:E|IS) PROJECT GUTENBERG EBOOK.*$",
         "ends_before": "^\\*\\*\\* END OF TH(?:E|IS) PROJECT GUTENBERG EBOOK"},
"document_segment_type": "play",
"levels": [
  {"segment_type": "act", "split": "pattern", "pattern": "^(?:#+ +)?ACT [IVX]+\\.?\\n\\n",
   "leading_segment_type": "front_matter"},
  {"segment_type": "scene", "split": "pattern", "pattern": "^[ \\t]*(?:#+ +)?SCENE [IVXL]+\\."},
  {"segment_type": "speech", "split": "paragraphs"}]
```

Try rules on your PC before proposing them:
`uv run --directory tools/text-corpus python -m dmw_text_corpus.convert --source <folder>
--output-directory <new folder> --rules <file>`, then read `findings.md`.

## Proof run: six Shakespeare plays

A corpus unlike annual reports (chapters of tables and notes) and the RG (abbreviated
Latin entries with numbered petitions): six plays from Project Gutenberg, public domain,
four as plain text and two as HTML, pinned by URL and SHA-256 in
[`tools/text-corpus/examples/shakespeare-plays.toml`](../../../tools/text-corpus/examples/shakespeare-plays.toml).
The files stay in `.local/`.

Run on 2026-10-20 on a disposable stack (own MongoDB container, server, web app and a
paired connector on this PC), in the web app, following the steps above:

| Step | What happened | Time |
|---|---|---|
| `just text-corpus-prepare .local/text-corpus/shakespeare-plays` | wheel built, 6 files copied into the workspace | 1 s |
| `just seed-text-corpus <email> plays` | project, empty corpus, 11 items merged | 12 s |
| "Ingest text documents", default rules | 6 documents; the tool ran 8 s on the connector. The findings showed the defaults did not fit: the TXT plays have no Markdown headings, so they went straight to paragraphs, with Project Gutenberg's licence text included. Merged anyway, to prove the path. | 4 min (a lost browser session included) |
| New version of *Segmentation rules* (the play rules above), proposed in the artifact editor and merged | one change set, checks passed | 1 min |
| "Ingest text documents" again | tool 6 s; the import changed all 6 documents and the corpus's segmentation; merged | 51 s from start to new corpus version |

Result in Sources: 6 documents (786,020 characters), cut into 30 acts, 109 scenes and
5,916 speeches, plus each play's front matter. Each has its file, format, title and both
digests as metadata. The converter on its own, from the command line: 2.5 s for the six
plays. The only finding: one speech in *The Tempest* longer than 6,000 characters.

Segment annotation checked on a disposable stack (2026-10-20): the starter's
"Annotate a document" Workflow ran with Codex (`gpt-6.1-sol`) on *The Tempest*,
`act.1/scene.1`. The document had 148,133 characters, the scene 5,176, and the frozen
input 7,705. It produced 55 annotations; every quote and absolute document span matched
the pinned scene. The temporary database and repository were removed after the check.

## Appendix: corpus-agnostic check

Checked on 2026-10-20 against Johannes's intent ("so we can input any corpus and export to
any other software", 2026-10-19, point 5; "agnostic to text data corpus", 2026-10-20) and
the requirements.

| Requirement | Evidence | Verdict |
|---|---|---|
| FR-CORPUS-1: import any stack of similar text documents | The import record is generic `{key, text, metadata?, segments?}` (`server/src/dmw/content/corpus/import_input.py:40-52`); metadata is free text to text. Before today the only way in for plain files was a corpus-specific converter; now `tools/text-corpus` and "Ingest text documents" take any folder of TXT, MD, HTML, DOCX and PDF. The plays imported without code changes. | met |
| FR-CORPUS-2: user-defined hierarchical segmentation by configuration | Server rules are data (`content/model/segmentation.py:39-132`); a corpus can also take each document's own tree (`source: input`, `:85-92`), checked against its text (`corpus/input_segments.py:131-203`). The server's rules allow one RE2 pattern per type and at most two child types per parent; headings, paragraphs and pages under one parent come from the converter's rules (`dmw-text-segmentation/1`), a reviewed artifact. Types and paths are the user's (`kernel/refs.py:174-177`). | met |
| FR-CORPUS-3: re-import changes only what changed | Unchanged documents keep their blob (`corpus/import_planning.py:1-5`); the converter's keys are file paths and its output bytes are deterministic. | met |
| FR-CORPUS-4: version plus ID | `VersionRef`, `SegmentRef` (`kernel/refs.py`). | met |
| Labels free, NER as one generic step | Label lists are free per project (`content/process/label_lists.py:27-59`); the annotate step reads a label list by a `label_list` selector and the subject by `subject_text` (`server/seed/processes/items/steps/annotate.json:26-67`). The placeholder is `{labels}`. MVP 1's annotate *prompt* names the register of petitions and its abbreviations; the text-corpus seed has a neutral prompt. | met in core; MVP 1's prompts are RG-worded |
| Language free | No corpus language in core; search uses `unicode61 remove_diacritics 2` without a stemmer (`content/search/sqlite_corpus_search.py:44-46`). Ontology display prefers `en` labels (`content/ontology/model_graph.py:188`), which is about the model, not the corpus. | met |
| Page maps optional and generic | Only the web app reads the metadata `pages` (`frontend/src/features/sources/document/pageMap.ts:17-47`); absent or invalid, nothing is shown. The text converter writes the same map for PDFs. | met |
| NFR-12: open source rather than reimplementation | The text converter calls markdownify, Beautiful Soup, mammoth, pdfminer.six and charset-normalizer, the libraries markitdown is built on ([choices](../../../tools/text-corpus/README.md#choices)). | met |
| NFR-17: reuse HisQu components | Not touched by this work. | n/a |

Corpus-specific remains, none in the server's import, segmentation or reference logic:

- `frontend/src/features/sources/document/DocumentMetadata.tsx:7` lists every metadata
  value, so the raw `pages` JSON shows as text next to the page links. Small fix: skip the
  keys shown elsewhere.
- `frontend/src/features/sources/import/corpusImport.ts:58-70`: the segmentation template
  `headAndNumberedParts` uses the RG's names `entry`, `head`, `subentry` (a template only).
- The connector profile is named `annual-reports` in settings written before today; the
  new profile `text-corpus` opens the same workspace.
- Manual import (Sources → Import) still takes only DMW's JSON Lines format; plain files
  come in through "Ingest text documents".
- MVP 1's prompts and steps (`server/seed/processes/`) speak of the register of petitions
  and its abbreviations; generalising them is a change to MVP 1's seed.
