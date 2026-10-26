# Your own text corpus: the generic starter

This seed puts **any** folder of text documents into a DMW project and lets a team start
exploring it right away. It is the corpus-agnostic counterpart of the annual-reports seed
([walkthrough](../../../docs/demo/mvp2/own-corpus.md)). Nothing in it names a domain: the
corpus, its segment types and its labels come from the team.

## What it holds

| Item | What it is |
|---|---|
| Workflow **Ingest text documents** | Runs for each upload into the corpus (Dokumente, Importieren, Lokal) or each new commit of a connected repository: the reviewed tool `convert_text_documents` converts the files of that commit, staged for the run, following *Segmentation rules*, and proposes the documents as an import into the Thread's corpus (*Convert the documents*); a participant reads the counts, segment sizes and warnings (*Check the findings*); a curator of the corpus merges. |
| Artifact **Segmentation rules** | `dmw-text-segmentation/1` (schema in `tools/text-corpus`): how files become documents and documents become segments. Starts as the converter's defaults: Markdown headings of levels 1 to 3, then paragraphs. Change it through a change set to fit your documents. |
| Tool **convert_text_documents** | A thin Python tool that pins `dmw-text-corpus` ([tools/text-corpus](../../../tools/text-corpus/README.md)) and the readers beneath it. |
| Workflow **Annotate a document** | The generic NER step: the agent marks a document with the label list, a participant reviews the marks, the annotations are proposed as a change set. Start it on a document. |
| Label list **Corpus labels** | A placeholder with one label (`person`). Replace it with your labels in a change set; *Annotate the document* names it by item ID and reads the newest version. |
| Corpus **Text documents** | Empty, with segments taken from the input. |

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

It keeps the definitions canonical and pinned, and writes *Segmentation rules* from the
converter's `default_rules.json`. `server/tests/seed/test_text_corpus_seed.py` checks the
items, the pins, the cross-item rules, the tool's version pin and the empty corpus.
