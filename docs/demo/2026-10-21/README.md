# Demo walkthrough: the v1 workflow as processes (sign-off 2026-10-21)

What the demo shows, in Johannes's words: the v1 development workflow modelled as
processes, the SHACL and consistency layers working, and talking with the LLM about the
process and changing it as data.

Everything shown is fictional: the invented register of Valdoria, its people, places and
ontology (`server/seed/processes/`). Start the stack with [RUNBOOK.md](RUNBOOK.md). The
screenshots in this folder come from the rehearsal on 2026-10-19 with Claude Code; ids and
times will differ on the day.

Plan about 25 minutes. Agent turns take 15 to 90 seconds each; the demo needs five.

For people new to DMW, the three-lesson [guide](../../../frontend/public/guide/index.html)
explains the same pages step by step. The app serves it at `/guide/index.html`; the start page and
the profile page link to it.

## 0. Before you start

Signed in as Ada Curator, project **demo** chosen, connector running, language EN.

## Push to QLever and query back

Start `just qlever-up`. Configure a `graph_store` export target at
`http://127.0.0.1:7019`, bearer token `fictional-exchange-token`, in the local
configuration's `[data.exports]` targets; restart the DMW server. In **Data**, accept
a fictional extraction, create a dataset version, and push it to that target.
At QLever's endpoint, run:

```sparql
PREFIX oa: <http://www.w3.org/ns/oa#>
PREFIX prov: <http://www.w3.org/ns/prov#>
SELECT ?segment ?turn WHERE {
  GRAPH ?data { ?annotation oa:hasTarget/oa:hasSource ?segment }
  GRAPH ?provenance { ?data prov:wasGeneratedBy ?turn }
}
```

Restart with `docker compose -f compose.exchange.yml restart qlever` and run the
query again: the push persists. Repeat the push to show idempotency. Finish with
`just qlever-down` to delete this disposable index. The [acceptance guide](exchange.md)
has the exact image, automated release/replacement test and NRESE exchange.

## 1. The process is data (2 min)

Click **Workflows** ([02](02-workflow-library.png)).

> "These six Workflows are v1's development workflow, rebuilt as data: the guideline
> generator, abbreviation expansion, modelling mode, extraction mode, drafting competency
> questions, and one to improve the process itself. They were loaded by one command as one
> reviewed change set."

Open **Modelling mode: annotate and model** ([03](03-workflow-view-collapsed.png)).

> "The main pipeline left to right: annotate, people review the annotations, the agent
> proposes the model change, DMW runs the checks, and an assistant on request. Above it,
> collapsed, what feeds it: the entry preparation and the annotation guideline."

Click **Expand all inputs** ([04](04-workflow-view-inputs-expanded.png)).

> "Preparing the entry is a tool, no AI: it writes out the abbreviations. The guideline is
> an artifact made by another Workflow; you can open that Workflow and the Thread that made
> this version."

(On a fresh stack the guideline says "Made by hand" until step 2 has run; run step 2
first if you want this view.)

## 2. A tool step with no AI: build the guideline (3 min)

**Threads → New Thread**, pick **Build the annotation guideline**, title it, **Start**.
**Go live…** → connector `dmw-demo`, agent **Claude Agent (claude-code)** → **Put live**.

The tool runs on the connector at once ([05](05-tool-turn-guideline.png)).

> "No prompt and no model: a reviewed tool ran on my PC with the label list and ontology as
> input, and proposed the guideline as a change set. The tool run records its runtime and
> what it produced."

Click **Open the review** ([06](06-review-guideline.png)): one artifact changed, all checks
pass. Click **Merge this version**.

## 3. Modelling mode on one entry (6 min)

**Sources** → **V12/0003** → **Start a Thread with this document** → **Modelling mode:
annotate and model** → **Start** → **Go live…** with Claude Code → **Put live**.

1. The abbreviations are expanded (tool), then the agent annotates
   ([07](07-annotate-turn-real-agent.png)).

   > "The agent marked the entry with the label list and submitted the annotations through
   > DMW's tools. Note what it says: no label covers the offices 'can.' and 'not. publ.'."

2. Click **Confirm** under the annotations (the human review step).
3. The agent proposes the model change. Point at the tool calls in the log: it searched
   the ontology, read slices, checked term usage and the competency questions, then
   proposed a change set. The **check** step runs on the server.
4. Open the review from the "Proposed change set" entry
   ([08](08-review-model-change-conflicts.png), [09](09-review-checks-shape-violation.png)).

   > "The consistency layer: one conflict, because the shapes check passed before and fails
   > now; 'to check' items that rely on terms whose meaning changed. The SHACL layer: one
   > violation on purpose. The entry names no diocese, and a benefice must belong to exactly
   > one. A faithful model leaves it out, and the curator decides." The consistency and
   > unsatisfiable-classes checks find nothing. Say exactly what ran, as the checks panel
   > now shows it: the "OWL 2 RL subset: 8 rules" (the OWL 2 RL rules with a false head that
   > DMW runs) and four patterns over the closure. That is no proof of consistency (AUD-12).

   Leave this change set open; it is the curator's decision.

(The check results also appear in the Thread as the step's output, as the same list the
review page shows, with a link to the review. Screenshot [16](16-check-step-in-thread.png)
predates this and still shows the raw value.)

## 4. Talk about the process and change it (6 min)

**New Thread** → **Improve this process** → title "Annotate offices" → **Start** → **Go
live…** with Claude Code. The first step asks what you need. Type, for example:

> The annotate step should also mark offices, such as "can." (canon) and "not. publ."
> (notary public) in entry V12/0003. Add an Office label to the label list and make the
> annotate step's prompt tell the annotator to mark every office with it. The modelling
> Workflow should use the new step version.

Click **Answer**. The assistant reads the dmw-authoring skill, the Workflow, step, prompt
and label list, validates its edits, and proposes them as one change set
([10](10-improve-thread-tool-calls.png), [12](12-improve-step-proposal.png)).

> "It changes the process the way we change the ontology: as versioned items in a change
> set. The step pins the new prompt version; the Workflow pins the new step version."

Open the review ([11](11-review-office-label.png), [13](13-review-step-change.png)): label
list, prompt, step and Workflow changed, all checks pass. Expand the prompt: its text shows
as a line diff, the new instruction in green. **Merge this version**.

In the rehearsal the request came in two rounds: asked generally ("change the process so
that annotating marks offices"), the agent added only the Office label, reasoning that the
step reads the label list's current version. A second request asked for the prompt change
and gave the step and Workflow edits. Both are valid; the wording above asks for both at
once.

## 5. A fork runs the new version (3 min)

Go back to the Thread **Model entry V12/0003** → **Fork**. Tick **Run the fork on the
newest versions of the model and this Workflow** ([14](14-fork-onto-new-version.png)) →
**Fork** → **Go live…** with Claude Code. In the fork, click **Run** next to `annotate`.

> "Same history, new process version. The turn names the new prompt and step versions, and
> now it marks the offices." ([15](15-fork-annotate-marks-offices.png)) "The original Thread
> is unchanged: it still runs the old Workflow version."

## 6. Ontology and data with provenance (3 min)

**Ontology** → class **Office** ([17](17-ontology-office.png)): versions on the left, one per
merged change set.

For data: **Sources** → **V12/0001** → **Start a Thread with this document** →
**Extraction mode: extract knowledge** → go live with Claude Code; when the extraction is
shown, click **Confirm**. Then **Data** → the result "Reviewed by a participant"
([18](18-data-provenance.png)).

> "Each statement names its exact source span, and its provenance was recorded by DMW when
> it happened: which step version, which Thread entry, who reviewed it. None of it comes
> from what the model wrote."

## 7. The same Workflow on many documents (optional, 4 min)

Do this in a Thread you host, whose Workflow ran well on its document (UC-8: vet first).
Click **Run on many documents**. Choose the documents (the whole corpus, some keys, or a
metadata value), optionally **only segments of this type**, and click **Show what it runs
on**. Set **At once** to 3, **Steps that need a person** to "Skip them: review at the
end", and **Proposals** to change sets of 6. Then click **Start the batch**.

The batch page shows the items running three at a time, the tokens used, the time left,
and each item's Thread. Every six finished items become one change set under **Reviews**.

> "Every call runs on my PC, with my own login. If I close the laptop, the batch pauses.
> When the connector is back, it goes on from where it was, and no finished call is ever
> paid twice. A failed item can be retried on its own."

Rehearsed on a disposable stack (2026-10-20): 18 scenes of *Julius Caesar* on Codex, with
the connector stopped halfway. The batch paused and resumed; there were 20 calls for 18
scenes (two interrupted ones were retried by hand), each sent once; 9 min in all.
[Evidence](../../components/workflows.md#as-built-batch-runs-fr-wf-5-aud-59-2026-10-20).
Codex and Claude Code do not report their context size: assert it once per project (the
**Go live…** dialog's override), or every item fails at once and the batch pauses after
three.

## Pairing a connector (if asked)

`dmw-connector pair <origin>` prints a code; the browser page shows which PC asks and its
key fingerprint ([01](01-pair-connector.png)). Model traffic leaves from that PC, with the
user's own Claude Code login.

## Rehearsal evidence (2026-10-19)

- **MCP over HTTP works with Claude Code.** The connector probe reports
  `@agentclientprotocol/claude-agent-acp 0.93.0, MCP over HTTP`, and the agent called DMW's
  tools through `POST /api/mcp` in every turn (`submit_annotations`, `search_ontology_terms`,
  `read_ontology_slice`, `find_term_usage`, `read_competency_questions`, `read_skill`,
  `read_skill_file`, `list_process_items`, `read_process_item`, `validate_definition`,
  `propose_change_set`, `run_checks`), each recorded as a tool entry in the Thread. The
  stdio bridge was not needed (docs/research/t3code-reuse.md, stage 0 check).
- Seven real agent turns ran the whole script (annotate, propose, three assistant turns,
  annotate in the fork, extract); the Threads show $0.08 to $0.81 per turn.

## Known rough edges (avoid on stage)

- An `@agent` message gives a reply without DMW tools (by design); process changes go
  through the "Improve this process" Workflow or a Workflow's assistant step.

Fixed since the rehearsal: **Run again** on a human step asks the participants again; the
check report in the Thread reads like the review's checks; the document page no longer
announces annotations for milestone M3 (annotations show in the Threads that made them);
SKOS annotations (`skos:definition`, `skos:example`, `skos:prefLabel`) no longer show as
information findings of their own; prompt, skill and artifact texts show a line diff in the
review. Screenshots were not retaken.


## Import competency questions from the CQ Manager

Use only the invented Cloudvale fixture at
`server/tests/content/fixtures/cq-manager-fictional.csv`. It matches the CQ Manager's
English CSV download with Question, ID, Tags and Example answer selected; it also
includes fictional author labels and links. No CQ Manager instance is needed.

1. Copy the demo project's UUID from DMW. Run from `v2/` (use the configured server
   URL and the fictional curator's email):

   ```powershell
   python tools/cq-manager/import_questions.py --server http://127.0.0.1:8000 --project <project-UUID> --email ada.fictional@example.invalid --export-date 2026-10-20 --file server/tests/content/fixtures/cq-manager-fictional.csv
   ```

2. Enter the fictional DMW password at the prompt. Open **Reviews** and the new
   **Import competency questions from the CQ Manager** change set. It proposes two
   questions. Inspect their example answers, tags and source provenance. Main still
   has no imported questions.
3. Run the command again: it reports no new original IDs, even while review is pending.
4. As a curator of competency questions, review and merge the proposal. The two items
   now have fixed versions and can be edited through normal DMW change sets.
5. Run it once more: no duplicate items or new proposal. This is a one-time migration
   (C-7); DMW has no live connection to the CQ Manager.

The native download omits SPARQL. Optional queries can be supplied in a `SPARQL`
column; the mapping is tested separately. See [format and limits](../../../tools/cq-manager/README.md).
