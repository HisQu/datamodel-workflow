# MVP 2 · Build plan and demo script

Status: proposed, 2026-10-20 · Part of [MVP 2](scope.md) · About one to two days with
four to five implementers in parallel lanes

## What is needed first

1. **The converter** (lane A) starts at once: it is outside `server/`, `frontend/` and
   `connector/`, so it does not collide with MVP 1's acceptance run, and everything else
   needs its output. Spec: [ingestion.md](ingestion.md).
2. **Seed files** (lane D) start at once too: they are data, validated offline with MVP 1's
   parsers. Spec: [datamodel.md](datamodel.md), [demo-workflows.md](demo-workflows.md).
3. **Server and frontend lanes** (B, C) start when MVP 1's acceptance run releases those
   folders. The demo works without them through two fallbacks: the rule-based
   segmentation (IN-5) instead of pre-split segments, and the agent path instead of forms
   (AU-2).

## Lanes and work packages

```mermaid
flowchart LR
  subgraph A[Lane A · converter, tools/annual-reports]
    A1[A1 skeleton, sources,<br/>fetch, fixtures] --> A2[A2 PDF reading:<br/>outline, layout, text]
    A2 --> A3[A3 tables]
    A2 & A3 --> A4[A4 documents, text,<br/>segments, metadata]
    A4 --> A5[A5 dry run, upload]
    A5 --> A6[A6 six reports,<br/>tune, findings]
  end
  subgraph D[Lane D · seed, server/seed/annual-reports]
    D1[D1 module, shapes,<br/>questions, labels] --> D3[D3 prompts, steps,<br/>Workflows, artifacts]
    D2[D2 tool and skills] --> D3
    D3 --> D4[D4 fixtures and<br/>seed tests]
  end
  subgraph B[Lane B · server, after the acceptance run]
    B1[B1 pre-split segments<br/>in import]
    B2[B2 validate and<br/>catalogue over HTTP]
    B4[B4 seed directory<br/>option]
    B5[B5 artifact usage read]
  end
  subgraph C[Lane C · web app, after the acceptance run]
    C1[C1 shared draft,<br/>validation, picker] --> C2[C2 step form] & C3[C3 artifact form<br/>and page] & C5[C5 graph edit mode]
    C4[C4 page numbers<br/>in Sources]
    C6[C6 library tabs,<br/>Ask the agent]
    C7[C7 readable review<br/>diffs]
  end
  B2 --> C1
  B5 --> C3
  B1 -.->|optional| A5
  A6 & D4 & B4 --> E1[E1 rehearsal on a<br/>fresh local stack]
  C2 & C3 & C5 -.->|optional| E1
```

| WP | What | Where | Needs | Size | Done when |
|---|---|---|---|---|---|
| **A1** | Package skeleton, `reports.toml` model and checks, `fetch` with `--pin`, manifest writer, fixture PDF generator (reportlab, test only) | `tools/annual-reports/` | — | 2 h | fixtures generate deterministically; fetch pins and re-checks a digest |
| **A2** | `PdfReader` port and the pdfplumber/pypdfium2 adapter: outline with view positions, page labels, words with fonts, header and footer removal, columns and asides, paragraphs, headings, hyphenation, normalisation; page-by-page with memory measurement | `dmw_ar/reading/` | A1 | 4 h | the fixture's pages read in the expected order with the expected blocks |
| **A3** | Tables: two strategies, header rows, caption, ragged rows, words in tables kept out of the text flow; `tables/` output | `dmw_ar/reading/tables.py` | A2 | 3 h | both fixture tables come out with the right rows and headers |
| **A4** | Documents per chapter with size guard and mid-page split; keys; metadata with `pages` and `part_type`; exclusions; outline document; text layout; segment trees; fallback `segmentation.json`; findings | `dmw_ar/assembly/` | A2, A3 | 3 h | golden files match byte for byte; every finding code has a test |
| **A5** | Dry run with the server's import and segmentation code (fallback now, pre-split after B1); upload through an import client shared with `tools/rg` | `dmw_ar/dry_run.py`, `tools/import-client/` | A4 | 2 h | dry run passes on fixtures; upload works against a local stack |
| **A6** | Convert the six reports; read the findings; tune `reports.toml` (outline level, part rules, exclusions); record peak memory and time | `.local/` only | A5 | 2 h | all six convert under 700 MB peak; no `error` finding left unexplained |
| **B1** | Pre-split segments in the import (ingestion IN-5): record field `segments`, tree validation, segmentation `source: input`; update content spec D-6, D-7 | `server/src/dmw/content/corpus/` | acceptance run done | 4 h | a pre-split fixture imports; invalid trees fail with the error model's codes |
| **B2** | `POST …/content/definitions/validate` and `GET …/content/step-catalogue` (AU-9), sharing the MCP tool's function | `server/src/dmw/api/routes/content/` | acceptance run done | 2 h | OpenAPI updated; route tests |
| **B3** | (optional) `search_corpus` with an optional key prefix, for `report-navigation` | `server/src/dmw/api/mcp/tools/corpus.py` | — | 1 h | a search limited to one report returns only its chapters |
| **B4** | Seed command takes a seed directory and an option for `prepared/` | `server/src/dmw/seeding/` | acceptance run done | 1 h | the annual-reports starter seed loads into a disposable project |
| **B5** | Artifact usage read for the artifact page (steps and skills that read an artifact, origin of each version) | module B, reusing the conflict check's item-usage scan | — | 2 h | the checklist page lists its readers and its producing Workflow |
| **C1** | Shared draft model, debounced validation hook, catalogue hook, definition preview with diff; move `ChangeSetPicker` to a shared folder | `frontend/src/features/processAuthoring/` (new) | B2 | 3 h | unit tests of the draft model |
| **C2** | Step form: tool and human first, then agent with prompt editor and placeholder wiring | same | C1 | 5 h | the three kinds produce definitions that pass the server's validation |
| **C3** | Artifact form (Markdown, JSON, glossary and checklist tables, CSV import) and artifact page | same, `features/items/` | C1, B5 | 4 h | glossary created by form merges; page shows versions, made by, read by |
| **C4** | Page numbers in the Sources view from `pages`; "open PDF at page" link | `features/sources/document/` | A4 output | 2 h | a table row shows "S. 28 (PDF 30)" and opens the PDF there |
| **C5** | Graph edit mode: `workflowDraft` reducer with tests, palette, ports, bind and unbind, reorder, role and start, exports, sub-workflows, Add to change set | `features/workflows/` | C1 | 6 h | "Analyse a chapter" can be built from its parts in the browser |
| **C6** | Library tabs; "Ask the agent" on items and nodes | `features/workflows/library/` | — | 2 h | each tab lists items; Ask the agent opens a prefilled Thread |
| **C7** | (should) Field-level diff for JSON items; Workflow graph diff on the review page | `features/reviews/` | — | 3 h | a Workflow change shows added and changed nodes |
| **D1** | Seed module, shapes, competency questions, label list from datamodel.md as seed files | `server/seed/annual-reports/` (seed data, written after the acceptance run or in parallel as a patch) | — | 2 h | parse and check offline; the fictional example passes |
| **D2** | Tool `find_candidate_passages.mjs` with tests; skills `disclosure-checklist`, `report-navigation` | same | — | 3 h | the tool runs on fictional units in the Node runtime |
| **D3** | Prompts, steps and Workflows (starter and prepared), reused MVP 1 items, standards excerpts (short EUR-Lex quotations with citations), glossary and checklist drafts; `repin.py` | same | D1, D2 | 4 h | every definition validates; pins current |
| **D4** | Fictional "Fabelwerk AG" fixtures and seed tests | `server/tests/seed/` | D3 | 2 h | seed tests pass in CI |
| **E1** | Rehearsal: fresh local stack, upload six reports, load the starter seed, run each Workflow once with a real agent, time it, adjust prompts, note fallback points | local | A6, D4, B4 | 3 h | the script below runs twice without a fallback |
| **E2** | Sanitised screenshots (fictional, or short quotations), speaker notes | `docs/mvp2/` | E1 | 1 h | |

**Critical path:** A1 → A2 → A4 → A5 → A6 → E1, about 1.5 days. D runs beside it. B and C
make the demo richer but are not on the critical path.

**Day plan, if both days are available:**

| | Lane A | Lane B | Lane C | Lane D |
|---|---|---|---|---|
| Day 1 morning | A1, A2 | (acceptance run) | (acceptance run) | D1, D2 |
| Day 1 afternoon | A3, A4 | B2, B4 | C1, C6 | D3 |
| Day 2 morning | A5, A6 | B1, B5 | C2, C3, C4 | D4 |
| Day 2 afternoon | support E1 | B3, fixes | C5, C7 | E1, E2 |

**If only one day is left:** A1 to A6 with the fallback segmentation, D1 to D4, B4, and the
agent path for all authoring. The demo then shows forms and graph editing as mockups.

## Risks

| Risk | Mitigation |
|---|---|
| Tables with only horizontal lines come out ragged | text strategy for columns; `tables/` output and findings show where; the demo picks chapters whose tables convert cleanly; Docling as a later backend |
| A 40-page chapter is slow or costly for the agent | the candidate-passage tool step; isolated sessions; `fit_to_budget` |
| Quotes fail on hyphenation or odd spaces | normalisation rules (IN-4); `submit_annotations` rejects a quote it cannot find, and the agent corrects it in the same turn |
| Forms or graph editing not ready | the agent path does every authoring step; mockups show the forms |
| Pre-split import not ready | the fallback segmentation (IN-5) |
| Copyright or personal data in screenshots | local project only; person chapters excluded; screenshots use fictional data or short quotations |

## Demo script (about 35 minutes)

Before: a fresh local stack; the starter seed loaded, which creates the empty corpus "Annual
reports" (segments from the input) and makes the author curator of it; a connector paired
whose permission profile opens a workspace folder to tools (`item_tools_workspace =
"read"`) and whose `[tool_runtimes.python] find_links` names the folder with the
converter's wheel (`uv build --wheel` in `tools/annual-reports`); the six PDFs in that
workspace (`annual-reports/<report id>.pdf`); five of them already ingested with the
Workflow below, Bayer 2025 left for the demo; two browser profiles (author and curator).
`prepared/` is ready to load if a live step fails. Fallback if ingestion fails live: the
converter's command line and the JSON Lines import (ingestion IN-7).

**0 · The question (2 min).** The researcher's problem: many companies and years,
500-page reports, intangibles spread over the management report, notes and sustainability
statement, figures and text. "The model is the hard part; filling it is quick." MVP 2 uses
MVP 1's machinery unchanged; only data is new.

**1 · Set up DMW with a new source (8 min)**

1. **Ingest a report, as a process** (Johannes,
   [2026-10-20](../sources/johannes-intent-2026-10-20.md#on-the-mvp-2-sources-and-ingestion-as-a-process-same-day-verbatim)).
   Start "Ingest a report" on the corpus "Annual reports". *Choose the report*: type
   `annual-reports/bayer-2025-de.pdf`; the PDF stays on the PC. *Convert the report*: the
   reviewed converter tool (Python, its environment pinned and locked) runs on the
   connector, about a minute for 430 pages; the Thread shows the runtime, its environment
   digest and the PDF's SHA-256. *Check the findings*: read them aloud: the chapters left
   out because they are about persons (letters, boards, the remuneration report, Bayer's
   note 34), tables split across pages, no page that needs OCR. Nothing is fixed silently.
   Choose *ready*.
2. Reviews → *Corpus imports*: the curator opens the proposal: 35 documents with their
   pages and segments, the source file by SHA-256, the tool version; merge: the new corpus
   version. Sources: open Bayer 2025 "Grundlagen des Konzerns", the subsection
   "Immaterielle Ressourcen"; a table row shows "S. 32"; the link opens the public PDF at
   that page.
3. Library: what came from MVP 1 unchanged (guideline tool and Workflow, assistant,
   "Improve this process", `ontology-lookup`), and what is new (one tool, two skills).
4. Thread "Draft competency questions": paste the researcher's questions; the agent
   drafts questions; decide; checks report "cannot run" (empty model). Then ask the agent
   to propose the seed module, shapes and label list (datamodel DM-3, DM-4, DM-6); review;
   merge; the checks pass and CQ-1 now runs.
5. Run "Build the annotation guideline": the same tool version as MVP 1 renders the
   intangibles guideline; merge.
6. Run "Map a report" on Bayer 2025's outline document: the agent marks where intangibles
   are discussed; review: the reading plan.

**2 · Versioned artifacts (6 min)**

7. Artifact form: "Intangibles glossary", nine terms in German and English; add to a change
   set; switch to the curator; merge: version 1. Edit one term: version 2 and its diff.
8. Run "Draft the disclosure checklist": the agent writes the checklist from the standards
   excerpts and proposes it; review; merge. The artifact page shows "made by" (Workflow and
   Thread entry), "made from" (excerpts and label list versions) and "read by".

**3 · Process steps (7 min)**

9. Step form, tool: "Find candidate passages" (the reviewed tool, the chapter's paragraphs
   and rows, the glossary, two parameters). The definition panel shows the stored JSON.
10. Ask the agent in "Improve this process": "Add an agent step that annotates the candidate
    passages with our labels and guideline, and offers the disclosure-checklist skill." The
    agent reads items, validates, proposes.
11. Step form, human: "Review the annotations".

**4 · Link Workflows (7 min)**

12. Graph editor: "Select candidate passages" with the tool step; export `candidates`.
13. "Find intangible disclosures": drag "Select candidate passages" into the inputs; bind
    `candidates` to the annotate step; add review, propose, checks, assistant; export
    `annotations` and `change_set`.
14. "Analyse a chapter": drag in "Find intangible disclosures"; bind its `annotations` to
    "Gather links"; try binding `change_set` to "Decide links" and read the refusal. Add to
    change set; the review shows the graph diff; merge.

**5 · Run it (8 min)**

15. Start "Analyse a chapter" on Mercedes-Benz 2025, chapter on research and development.
    The tool step keeps the passages worth reading (no model, no cost); the agent annotates;
    review; the agent proposes terms, shapes and the chapter's ABox example with evidence;
    checks run (shapes, questions, consistency). "Gather links" finds the notes table on
    capitalised development costs and the 2024 chapter; decide; propose links; checks
    (links stay within one company, one year back).
16. Review as curator: one change set with model change, example and links; CQ-2, CQ-5,
    CQ-6 results; merge.
17. If time: "Extract disclosures" on a SAP chapter with the released model; the Data view
    shows a figure with its provenance down to the segment and its page.

**6 · Close (2 min).** Count what was new: zero lines of server, connector or web code for
annual reports; one external converter; data items. Next: structured figures in extraction
(Q-91), ESEF figures as a cross-check, "Use in my project" copying.
