# Walkthrough: MVP 2, annual reports as one example corpus

DMW works on any corpus of text documents (FR-CORPUS-1). This walkthrough uses one
example: six public annual reports. It shows setting DMW up from scratch with a new
source, creating process steps, skills and versioned artifacts, linking Workflows, and
running agents on the result. Nothing in the server, connector or web app is about annual
reports; the domain is data and one external converter ([scope](../../mvp2/scope.md)).
To show DMW on your own documents instead, see
[Bring your own text corpus](own-corpus.md). For a first, slower tour of the pages, see
the help in the app (`/help`).

Set up with [RUNBOOK.md](RUNBOOK.md) first (about 25 minutes, mostly waiting). The
screenshots come from the rehearsal on 2026-10-19 on a fresh clone, with Claude Code and
Codex logged in; IDs and times will differ for you. They show short excerpts of public
reports only.

Plan about 45 minutes. The times below are from the rehearsal.

| Part | What runs | Time | Cost |
|---|---|---|---|
| Ingest one report | the converter on your PC, no model | 50 s to 2.5 min per report | none |
| Merge an import | the server | under 2 s | none |
| "Map a report" | Claude Code | 30 to 35 s | $0.27 to $0.55 (reported by Claude Code) |
| "Start the data model" | Claude Code | about 4 min, checks included | about $1.70 |
| "Draft the disclosure checklist" | Codex | 1.5 to 2 min | Codex reports tokens (about 40,000 new and 440,000 cached input), no cost |

## 0. Before you start

Signed in, project **reports** chosen (top left), `just connector-run` running, the top bar
says **Server connected**. Language EN or DE.

## 1. Ingest the reports (5 before, 1 live; 10 min)

Five reports go in beforehand, Bayer 2025 live. Each is one Thread on **Ingest a report**.

1. **Threads → New Thread**, pick **Ingest a report**, title it ("Ingest Bayer 2025"),
   **Start**, open the Thread.
2. *Choose the report* waits first: type `annual-reports/bayer-2025-de.pdf`, **Answer**.
   The PDF stays on your PC.
3. **Go live…** ([01](01-go-live-profile-fallback.png)). DMW picks the permission profile
   **annual-reports** by itself and says why: the first step reads a file from your
   workspace. That profile opens the workspace to reviewed tools, and to nothing else.
   Leave the agent as it is (no agent runs here). **Put live**.
4. *Convert the report* runs on the connector, in Python, with the converter pinned by
   version: about a minute for 430 pages. On a PC where this converter version has not
   run yet, the step first stops and asks you to approve it on the connector's approval
   page; approve, then **Return to failed step** ([README, step 5](../../../README.md#5-start-a-first-run)). The first run installs its environment
   (a few seconds more). The tool run shows the runtime, its environment digest, and the
   PDF's SHA-256.
5. *Check the findings*. Read them aloud: the chapters left out because they are about
   persons (the letter, the boards, the remuneration report, Bayer's note 34), no page
   that needs OCR, tables split across pages. Nothing is fixed silently. Choose **Ready for
   a curator to merge**, **Answer**.
6. **Reviews → Corpus imports → Import: bayer-2025-de.pdf (35 documents)**
   ([02](02-import-proposal.png); the screenshot shows the older title): the source file
   by SHA-256, the tool and runtime, 35 documents in the report's order with their
   printed and PDF pages and their segments. As the project's creator you curate the
   corpus, so you see **Merge: new corpus version** and **Scrap**; a contributor sees the
   page but cannot merge. Write why, **Merge: new corpus version**.
7. **Sources**: open a Bayer 2025 chapter; a segment shows its page and links to the public
   PDF at that page.

Repeat 1 to 6 for `bayer-2024-de`, `mercedes-benz-2024-de`, `mercedes-benz-2025-de`,
`sap-2024-de` and `sap-2025-de` before the demo. They took 49 s to 2.5 min each; SAP 2025
gives 185 documents.

## 2. Agents need two facts once (3 min)

The first time a Thread with agent steps goes live, **Go live…** says what it does not
know about the model. Claude Code and Codex report their models and whether they reason
(the connector opens one session of each when it starts), but not their context size, and
DMW does not guess. The annual-report steps need 32,000 to 128,000 tokens.

1. In **Go live…**, under the model's facts, click **Assert context_tokens for this
   project…**.
2. Give the override a name ("Context of our agents"). Enter what the vendor documents,
   for example 200,000 for Claude Code's models, with a short reason. **Add an assertion**
   for Codex (`@agentclientprotocol/codex-acp`, `*`, `context_tokens`) the same way.
3. **Add to change set**, **Open its review**, **Approve**, **Merge this version**.
4. Start the Thread again (a new Thread is bound to the content version with the override).

## 3. Map a report with Claude Code (3 min)

1. **Sources** → `bayer-2025-de/outline` → **Start a Thread with this document** → **Map a
   report** → **Start**.
2. **Go live…**: Claude Code, its default model, profile `dmw_tools_only`. **Put live**.
3. In about 30 seconds the agent marks the chapters that probably discuss intangibles
   ([03](03-map-a-report.png)); in the rehearsal it found 12, among them "Immaterielle
   Ressourcen" in the management report and note 14 on goodwill and other intangibles.
4. *Review the map*: correct a mark if you like, **Confirm**. **Reviews**: the change set
   "Annotations of bayer-2025-de/outline, from step map_report"; approve and merge the
   annotations; they are the reading plan.

## 4. Start the model (6 min)

1. **New Thread → Start the data model**, Go live on Claude Code.
2. *Describe the model*: paste what the researcher wants, for example: "Intangible assets in
   annual reports: goodwill, capitalised development costs, patents and licences, brands,
   customer relationships, the workforce. For each disclosure: company, year, report part,
   the figure with unit and date, and the passage. Questions: which intangibles does a
   company report, and where? How did capitalised development costs change between years?
   Which disclosures appear both as a figure in the notes and as text in the management
   report?" **Answer**.
3. The agent reads the label list, the competency questions and the conventions, proposes
   an ontology module, its shapes, a new version of the label list and the questions'
   SPARQL as one change set, and runs the checks (about 4 minutes).
4. **Reviews**: the curator reads the change set, its checks and conflicts; **Approve**,
   **Merge this version**.
5. **Data model → Checks → Checks on the project's examples.** Green checks and a question that
   expects no answer on an empty sample do not show that a figure can be extracted
   (ADR-0045). The version is ready only once a reviewed example states a known figure
   with its amount, currency, scale and fiscal year, its quote is found in the passage it
   names, and its question finds those values. Whether the quote says that figure is the
   reviewers' check, not DMW's. The live model of this section has no such example yet, so
   it reads "not shown yet". The prepared layer holds one (640 million EUR of
   development-cost additions, FY2025) without a passage, and says so. Naming the passage of
   your own report takes a change set to that example; the page has no example editor yet.
   A wrong quote or a missing value is refused with its reason; a change that breaks the
   example is refused at the merge already. A repair is a new data model version: check it
   there, then start a **new** Run bound to it; a Run pinned to the old version keeps the
   old data model.

## 5. Versioned artifacts and a checklist from Codex (6 min)

1. **Workflows → Artifacts → New artifact**: "Intangibles glossary", schema
   `dmw-term-glossary/1`, a few terms in German and English. **Add to change set**;
   merge: version 1. Edit one term: version 2 and its diff.
2. **New Thread → Draft the disclosure checklist**, **Go live…** on **Codex**, **Put live**.
   Codex writes the checklist from the standards excerpts (16 items in the rehearsal),
   checks it with `validate_definition` and proposes it as a new version of the checklist
   artifact (about 1.5 minutes).
3. **Reviews**: merge it. The checklist's page shows who or what made each version and
   what reads it.

## 6. Steps and skills in the browser (6 min)

1. **Workflows → Steps → New step**: a tool step "Find candidate passages" with the
   reviewed tool, or a human step "Review the annotations". The definition panel shows the
   stored JSON and the server's checks as you type.
2. **Workflows → Skills → New skill** ([04](04-new-skill-form.png)): a name such as
   `figure-check`, a one-line description of when to use it, the instructions in Markdown,
   and bundled files: a reviewed tool (pinned) and an artifact (read at each Thread's
   version). **Add to change set**, approve and merge.
3. Optional: **Improve this process** and ask the agent to add an agent step that annotates
   the candidate passages with the labels and the guideline.

## 7. Link Workflows (6 min)

The graph editor: **Workflows → Select candidate passages → Edit**. Export `candidates`;
in "Find intangible disclosures" drag "Select candidate passages" into the inputs and bind
`candidates` to the annotate step; in "Analyse a chapter" drag in "Find intangible
disclosures" and bind its `annotations` to "Gather links". The review of the change set
shows the graph diff.

If a live step fails, load the prepared layer instead: `just seed-annual-reports-prepared <your
email>`. It brings the model, the glossary, the checklist and the linked Workflows. Load
it **before** merging a model built live: on top of one, its change set conflicts with the
live model, and the command stops and leaves the change set in **Reviews** for a curator
to scrap.

## 8. Close (2 min)

Count what was new: no line of server, connector or web code for annual reports; one
external converter; data items. The PDFs never left the PC; the corpus names each by its
SHA-256.

## With your own API keys

Everything above uses your Claude Code and Codex logins. The four API routes (OpenAI,
Anthropic, Gemini, KISSKI) were built and tested only against a local fake provider
through the real, pinned GTA. To try one with your key, see
[RUNBOOK.md, section 3](RUNBOOK.md#3-your-own-api-keys-optional-may-be-billed): store
the key with `just connector-key <provider>` (checked with the provider first, free), run
two turns in one Thread, and look at the second turn's **cached input** figure.

## What the rehearsals did not drive by hand

On 2026-10-20 a fresh clone was driven again through sections 0 to 3: the seed, Bayer
2025 ingested (1 min) and merged, the context assertion approved and merged, and "Map a
report" with Claude Code (about 1 min, 12 marks). Not yet driven by hand:

- the graph editor (section 7) and the glossary form (5.1): built and tested in the MVP 2
  work packages, checked through the prepared layer and their tests, not by clicking;
- "Analyse a chapter" end to end (build plan step 15) with an agent.

## Report back

While you test, note for the roadmap, with the section number and the time:

- **What broke:** the step, what you saw (an error, a problem entry, a button that did
  nothing), and what you did next.
- **Where it was slow:** anything that took much longer than the times above, or where you
  waited without knowing whether something was happening.
- **What was unclear:** a word, a button or a page you had to think about, and what you
  expected instead.
- **What you missed:** something you wanted to do and could not, on this corpus or with
  your own documents.

A line each is enough. Screenshots only of public report content.
