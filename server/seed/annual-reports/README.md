# The second example: intangibles in annual reports (MVP 2)

This folder is the seed of the MVP 2 demo ([scope](../../../docs/mvp2/scope.md)). A
researcher studies how companies disclose intangible assets in their annual reports:
goodwill, development costs, patents, brands, but also the skills of the workforce, which
no balance sheet shows. The same asset appears in the management report, in the notes and
in the sustainability statement, as figures and as text, year after year. The demo shows
how a team starts a data model for this with DMW and builds the process around it,
reusing MVP 1's machinery without a line of domain code.

**Everything here is invented or quoted with its source.** The company "Fabelwerk AG",
its chapters and its figures do not exist. No text from a real report is in this folder;
the real reports are converted and imported locally only
([ingestion](../../../docs/mvp2/ingestion.md)). The standards excerpts quote EU legal
texts, each with its regulation and paragraph.

## Three parts

| Folder | What it is | When it is used |
|---|---|---|
| `items/` | **The starter project**: everything the team has before the demo begins. The processes reused from MVP 1, one new tool, two new skills, the standards excerpts, and the Workflows the demo runs but does not build. | Loaded when the demo project is set up. |
| `prepared/` | **What the demo makes live**: the model (module, shapes, eight competency questions, the label list with 13 labels), the glossary, the drafted checklist, and the steps and Workflows built in the browser. Two invented examples show a modelled chapter. A third holds a known figure, with one question bound to it and two test data that must fail: the case the model's readiness for its task is shown on (ADR-0045). | Only as a fallback, if a live step fails during the demo. Loaded on top of the starter. |
| `fixtures/` | Invented Fabelwerk chapters (2024 and 2025) in the converter's output shape: text, pre-split segments, page maps. | Tests only. |

**The source list.** `items/artifacts/annual-report-sources.json` is the converter's
`tools/annual-reports/reports.toml` as JSON (`just seed-repin annual-reports` writes it, as `repin.toml` names it, so the two never drift).
The converter tool finds the chosen PDF in it by SHA-256 and converts it with its settings,
including the chapters left out because they are about named persons (IN-8; Bayer's note
34 among them). A report not in the list is refused: add it there and have that reviewed.

**The connector side.** The tool needs the PC owner's opt-in: a permission profile with
`item_tools_workspace = "read"` and a workspace holding the PDFs, and
`[tool_runtimes.python] find_links` naming a folder with the converter's wheel. uv installs
the rest from the tool's pinned block. `just configure-local` writes the profile
`annual-reports` and both folders into the connector's settings, and `just annual-reports-prepare`
fills them (README.md, "3. Load the annual-reports example").

The demo creates the model, the glossary and several steps live, so the starter does not
contain them. Three starter items are **placeholders** that the demo fills: the label list
(one screening label), the disclosure checklist (empty) and the annotation guideline (a
note saying it is not built yet). Steps that read them name them by item ID, so filling
them means a new version of the same item, and those steps read the new version at once.

## The Workflows

| Workflow | What it does, in plain words | In |
|---|---|---|
| **Ingest a report** | Puts one annual report into the corpus as a process. A person names the PDF in the workspace folder on their PC; a reviewed converter tool (Python, the converter of `tools/annual-reports` pinned by version) turns it into one document per chapter on that PC and proposes them as an import into the corpus; a person checks the converter's findings; a curator of the corpus merges the import. The PDF never leaves the PC; the corpus version records its SHA-256, the tool version and who approved it. | starter |
| **Map a report** | The agent reads only the report's table of contents and marks the chapters that probably talk about intangibles. A person corrects the marks; the result is the team's reading plan for that report. Run on the outline document once the import is merged. | starter |
| **Start the data model** | A person says what the model should cover. The agent proposes a small ontology, its shapes, the label list and queries for the team's questions, built on the accounting standards by citing them, not copying them. DMW runs the checks. | starter |
| **Draft the disclosure checklist** | The agent turns the standards excerpts into a checklist: what a report must disclose about intangibles, item by item, in plain words, each with its paragraph and the labels that fit. Curators review it; the checklist then records that this Workflow made it. | starter |
| **Link disclosures across parts and years** | For one chapter, the agent looks for the same figures and topics elsewhere in the same report and in the previous year's report. A person decides which links are right. The agent writes the kept links into the model, each side with the passage it comes from, and DMW checks that links stay within one company and go back exactly one year. | starter |
| **Select candidate passages** | A tool, with no AI and no cost, keeps the paragraphs and table rows of a chapter that mention words from the team's glossary, so the agent reads 20 passages instead of 40 pages. | prepared |
| **Find intangible disclosures** | Modelling mode for a chapter: select the passages, the agent marks what they disclose, a person checks the marks, the agent proposes what the model is missing together with the chapter written in the model, with evidence; DMW runs the checks. | prepared |
| **Analyse a chapter** | "Find intangible disclosures" followed by the link steps: the checked marks of the first feed the second. This is how Workflows are connected. | prepared |
| **Extract disclosures** | Extraction mode for a released model: the agent states every disclosure the model can express as instance data, each statement with the passage that says it, so researchers can compare companies and years, down to the page. A person reviews the statements; a curator accepts them into the knowledge data. Derived from "Find intangible disclosures" (D27). | prepared |
| **Build the annotation guideline**, **Draft competency questions**, **Improve this process** | From MVP 1. The guideline tool is the same version; only the label list it reads is this project's. | starter |

## What comes from MVP 1

Copies with their own item IDs: an item ID is unique on a server (content D-3), so this
seed and MVP 1's load into one server side by side. The server refuses an item whose ID
another project already holds.

- **Unchanged** apart from the IDs (and the version pins those imply): the guideline tool,
  the skills `ontology-lookup` and `dmw-authoring`, the assistant step and its prompt, the
  request, decision and check steps, "Improve this process", the guideline placeholder and
  the process formats reference.
- **Adapted**: the guideline step (this project's label list and trigger phrases), the
  modelling conventions the `ontology-lookup` skill bundles (now about reports, figures and
  evidence), and the prompt of "Draft competency questions" (it named the register of
  petitions). Their Workflows pin these copies.

The tests compare these files with MVP 1's seed, so a copy cannot drift unnoticed.

## Where this seed differs from the design documents

These are choices made while building; each is a question for Johannes.

1. **"Start the data model" is new.** The demo script asks the agent to propose the
   module, shapes and label list, but no MVP 1 step may propose ontology modules and
   shapes together with a label list without chapter annotations. This small Workflow
   does it.
2. **The label list and the checklist are placeholders in the starter**, not absent:
   the guideline step, "Ingest a report" and "Draft the disclosure checklist" must name
   them by item ID before the demo creates their content.
3. **The skill `report-navigation` bundles no glossary.** The glossary is made by hand
   in the demo, so a starter skill cannot name it; the skill searches with the model's
   German wordings and the figures instead.
4. **"Find candidate passages" returns paragraphs first, then table rows**, each in
   reading order: a text unit has no position, so the two lists cannot be merged exactly.
5. **The standards excerpts quote the Official Journal word for word.** Each quotation
   was checked on 2026-10-19 against Regulation (EU) 2023/1803 (IAS 36, IAS 38, IFRS 3)
   and Delegated Regulation (EU) 2023/2772 (ESRS S1) as published; text outside
   quotation marks summarises. The checklist paraphrases the same paragraphs.

## Folder layout and upkeep

```
items/       starter: tools/ skills/ artifacts/ prompts/ steps/ workflows/ label-lists/
corpus/      corpus.json (its name) and segmentation.json (segments from the input): the
             corpus starts empty and is filled by "Ingest a report"
prepared/    fallback: ontology-modules/ shapes/ competency-questions/ few-shot-examples/
             label-lists/ artifacts/ prompts/ steps/ workflows/
fixtures/    documents/<report>.jsonl  segments/<report>.jsonl  segmentation.json
repin.toml   the artifact `just seed-repin` writes from reports.toml
```

Steps and Workflows name exact versions of what they use. After editing a definition, run
`just seed-repin annual-reports` (dmw/seeding/seed_repin.py). Each layer's pins name the
versions current once it and the layers before it are loaded.

The tests in `server/tests/seed/test_annual_reports_*.py` check that every item parses,
that pins are current, that the definitions pass DMW's checks with and without the
prepared layer, that the invented model and examples pass their shapes and questions, that
a broken sample fails each shape rule, that the fixtures import and cite the right pages,
and that the tools run on the fixtures.

## Loading it

With the server running, `just seed-annual-reports <curator>` loads the starter and
`just seed-annual-reports-prepared <curator>` adds the prepared layer. By hand, from `server/`:

```
uv run dmw-seed-processes --project <name> --email <curator> --server <origin> \
    --seed-directory seed/annual-reports [--with-prepared]
```

`corpus/` creates the empty corpus "Annual reports" and makes the user curator of the
project's corpora, who merges the imports "Ingest a report" proposes. `items/` is loaded as
one change set. `--with-prepared` loads
`prepared/` after it as a second change set; it gives the starter's placeholders (label
list, checklist) their prepared versions as new versions of the same items. Running it
again changes nothing that is already there.
