# Your own text corpus: the generic starter

This seed puts **any** folder of text documents into a DMW project and lets a team start
exploring it right away. It is the corpus-agnostic counterpart of the annual-reports seed
([walkthrough](../../../docs/demo/mvp2/own-corpus.md)). Nothing in it names a domain: the
corpus, its segment types and its labels come from the team.

## What it holds

The project pins the DMW library ([seed/library](../library/README.md), `seed.json`
`libraries`), which holds the import: the Workflow **Ingest text documents**, its steps
and the tool `convert_text_documents`. The library's Workflow reads the rules by the role
`segmentation_rules`, and this project binds the role to its own rules, the way a project
created in the app gets its copy of the library's starter rules (F16).

| Item | What it is |
|---|---|
| Artifact **Text corpus bindings** | `dmw-bindings/1`: binds `segmentation_rules` to *Segmentation rules* and names the library's "Ingest text documents" as a Workflow the project runs. The loader pins the library's latest version. |
| Artifact **Segmentation rules** | `dmw-text-segmentation/1` (schema in `tools/text-corpus`): how files become documents and documents become segments. Starts as the converter's defaults: Markdown headings of levels 1 to 3, then paragraphs. Change it through a change set to fit your documents. |
| Workflow **Annotate a document** | The generic NER step: the agent marks a document with the label list, a participant reviews the marks, the annotations are proposed as a change set. Start it on a document. |
| Label list **Corpus labels** | A placeholder with one label (`person`). Replace it with your labels in a change set; *Annotate the document* names it by item ID and reads the newest version. |
| Corpus **Text documents** | Empty, with segments taken from the input. |

"Ingest text documents" runs for each upload into the corpus (Dokumente, Importieren,
Lokal) or each new commit of a connected repository: the reviewed tool converts the files
of that commit, staged for the run, following the bound rules, and proposes the documents
as an import into the Thread's corpus (*Convert the documents*); a participant reads the
counts, segment sizes and warnings (*Check the findings*); a curator of the corpus merges.
`just seed-text-corpus` loads the library first.

## The connector side

The tool reads only the files staged for its run
([content.md D-18](../../../docs/components/content.md#d-18--one-way-in-for-documents-the-workspace-with-the-project-files-per-run-f4)),
so it needs a permission profile that allows reviewed tools, and
`[tool_runtimes.python] find_links` naming a folder with the converter's wheel.
`just configure-local` writes the profile `text-corpus` (settings written earlier have
`annual-reports`), and `just text-corpus-prepare` builds the wheel.

## What comes from MVP 1, and what does not

*Annotate the document* and *Review the annotations* follow MVP 1's annotate and review
steps (`seed/processes/items/steps/annotate.json`, `review-annotations.json`) with their
own item IDs, since an item ID is unique on a server. They are adaptations, not copies:
MVP 1's annotate prompt and step speak of the register of petitions and read its
abbreviation expansion and guideline, which a general corpus does not have. Drafting the
data model (MVP 1's *Modelling mode*, the annual-reports seed's *Start the data model*) is
not in this starter yet: both rest on domain prompts and conventions.

## Upkeep

After editing a definition, run from `server/`:

```
uv run python seed/text-corpus/repin.py
```

It runs the library's `repin.py` steps on this folder: it keeps the definitions canonical
and pinned, and writes *Segmentation rules* from the converter's `default_rules.json`.
`server/tests/seed/test_text_corpus_seed.py` checks the items, the pins, the cross-item
rules, the library pin and the bound role, the library tool's version pin and the empty
corpus.
