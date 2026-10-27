# Decisions pending for Johannes (2026-10-26)

Collected from the Opus audits (`opus-audit-mvps`, `opus-audit-process`), the engine step audit, proposed
ADR-0026/0027, the workflow-graph design and Johannes's notes of 2026-10-26. Each decision has an ID to answer by,
what is at stake, his earlier words, the options and a recommendation. Answers go verbatim into
`docs/sources/johannes-intent-*.md`; built items then leave "provisional".

## D1 · Every action that changes the data model is a process step

**At stake:** today only proposing and checking are steps. Review, merge, accepting data, release and export are
page buttons or hidden handlers, so a Thread never learns its proposal was merged or sent back, and the process
"stops where the data starts". v1 had review and accept as steps; an agent-written inventory row moved them to
pages without asking.
**You said:** "Review is simply a process step … we need to treat any actions that interact with the datamodel as
process steps" (25 Oct); "With ofc someone to review and approve it ultimately, but the permission system needs to
be flexible enough that the admins can decide who does that" (19 Oct).
**Options:** (a) ADR-0026 as drafted (change-set review and merge only); (b) widen it to every data-model-changing
action, built in slices; (c) keep pages.
**Recommend (b), in three slices:** 1. annotation review (already being built, D2); 2. review and merge of model
and process change sets as person and built-in tool steps; 3. accept data, release (with D4's checks) and export
as steps. The Reviews page becomes a view over open review steps. With it, ADR-0026's sub-questions: a merge may
run after the curator's explicit request without their PC online (authority re-checked at execution); new input
waits while an action runs; existing data and pinned Workflow versions stay valid.

## D2 · What the reviewer saves is what gets proposed

**At stake:** the annotation proposal is filed when the agent's turn ends; the person review can only confirm and
its result is thrown away for annotations. The carried v1 span editor is unused.
**You said:** "why is review not after the output comes in?" (26 Oct).
**Options:** (a) the person step is the review; the proposal is made from its answer, edited in the v1 span editor;
(b) keep the turn-end proposal and let the review edit the open change set.
**Recommend (a).** It is how v1's annotation review worked and what the workflow graph already implies. Being built
now (marked provisional until you answer).

## D3 · May the creator merge their own change?

**At stake:** every walkthrough has the presenter merge their own change sets, which relies on the default
`creator_curates = true` that you never accepted.
**You said:** the 19 Oct quote under D1.
**Options:** (a) keep `true`; (b) `true` only while the creator is the project's only member; (c) `false`.
**Recommend (b),** with the admin able to change it per project: solo work stays easy, teams get four eyes.

## D4 · A release checks the whole, not only each part

**At stake:** SHACL runs when each result is submitted, but a release freezes accepted results, possibly from
different data model versions, without checking them together; the consistency check runs 8 OWL 2 RL rules and
never on the merged result, while the walkthrough says "pass".
**You said:** "SHACL and RDF rules are the semantic layer … They are the main gate … we can't just omit SHACL for
ABox acceptance" (20 Oct).
**Recommend:** a release re-checks every member against one data model version (SHACL) and runs the consistency
check on the merged release; a failing release can't be exported. State in the UI exactly which rules ran.

## D5 · One process library, no copies

**At stake:** the generic process exists three times (MVP 1 seed, MVP 2 seed, library), against accepted ADR-0021,
and the copies already drifted. RG uses the library correctly but likely can't "Improve this process" on a library
step.
**You said:** "rather than copying everything" (19 Oct); the copies were flagged and rejected on 20 Oct.
**Recommend:** move MVP 1's and MVP 2's generic items to library pins now and delete the copies; changing a library
process from a project becomes one guided flow: propose the change in the library, then update the project to the
new library version.

## D6 · Forks onto new data versions

**At stake:** a fork can refresh the model and Workflow versions but not the corpus or document version, so MVP 3
had to "start a new Thread" for the changed entry. And forking onto a new Workflow version resets all progress
(engine audit E-02).
**You said:** "like a thread fork in ChatGPT … but with other process nodes, and therefore other inputs and versions
of the rest of the artifacts, like a newer datamodel …" (Q-14, 19 Oct).
**Recommend:** the fork dialog offers corpus and document versions too; a fork onto a new Workflow version keeps
the progress of unchanged steps.

## D7 · Tool consent

**At stake:** tools run on the PC owner's machine; each exact version is approved once on a separate local page
that looks unlike DMW and shows no code. Your own tools ask too.
**You said:** "Tools built should be approvable easily, maybe even autoapprovable" (21 Oct); you agreed signed
reviews come before automatic approval (21 Oct); "why are not tools just there, approved by default, that the user
built?" (26 Oct).
**Options:** (a) as today; (b) tools you wrote or approved, or from projects you curate, run on your PC without
asking; other people's tools are approved inside the app with their code and the diff to the last approved
version, the decision still stored and enforced by your connector; (c) everything automatic.
**Recommend (b).** It keeps the safety reason (nobody else's code runs on your PC unasked) and removes the ritual.
It relaxes the signed-review condition only for your own tools; an amendment to ADR-0015 records it.

## D8 · A plain `@agent` message can work on the process

**At stake:** by default `@agent` only has memory tools; the processes-as-data loop works only through the
dedicated "Talk to the process assistant" step.
**You said:** "being able to talk with your llm about it and make it itself data to be changeable" is the MVP
acceptance criterion (20 Oct).
**Recommend:** `@agent` gets the process assistant's read-and-propose tools by default; proposals still go
through review (D1), and the permission profile still applies.

## D9 · Shared Threads run on each member's own agent (Q-101)

**At stake:** decided on 20 Oct, not built.
**You said:** "i thought they would run the thread relayed to their own agents if they share the context" (20 Oct);
the server-key exception of 21 Oct.
**Recommend:** build it as decided for subscriptions; turns on admin-held server keys may use the pool where its
terms allow.

## D10 · When is MVP 3 done?

**At stake:** the plan's own check ("click path without a fallback") is recorded as not met; the walkthrough still
says PASS everywhere; no `mvp-3` branch exists.
**Options:** (a) now, with fallbacks named; (b) after reviewed RG shapes, ResearchSpace configuration as a step
inside DMW, and per-result impact decisions in the UI; (c) after all of D1.
**Recommend (b):** the plan's own bar, removing the three fallbacks. The reviewed shapes need RG modellers
(Daniel's team?); I'll prepare the request. Until then the walkthrough says "not yet accepted".

## D11 · Guideline and coverage tools: JavaScript or v1's Python

**At stake:** v1's `rg_ontology_processor` was re-implemented in JavaScript for MVP 1, marked "to be replaced after
sign-off" (W2-8, NFR-17).
**You said:** reuse components, don't rebuild them; present the options first (20 Oct).
**Recommend:** replace the JavaScript tools with the pinned Python package, improved by PRs in its own repo.

## D12 · The provisional register and a decision register

**At stake:** 86 "built provisionally" mentions with no register and no recorded answer, including who may merge,
run or publish; 59 "As built" sections act as a second spec; your requests have no tracker.
**Recommend:** one register in the repository of your requests and decisions (open, decided, built, accepted),
with a check that fails when something is "built provisionally" without an entry; then one sitting with you to
accept, change or reject each row, starting with creator merges, invitations, companion sign-in and submission,
export and withdrawal.

## D13 · Savepoints (ADR-0027) and seeds

**Recommend:** a recovery code shown once, kept offline (nothing unlocks by e-mail alone); a short write pause
while saving until every repository head is recorded in the database; restore first only into empty or
accounts-only instances, matching accounts by verified e-mail; connectors pair again and instance secrets are set
up again after a restore; savepoints expire (I propose 90 days, your call) and later deletion requests are applied
before a restored instance goes live. Seed format v2 (source provenance, review history as external evidence,
invitations without secrets, the credential generation) is built provisionally under this ADR.

## D14 · Workflow graph details

**Recommend the designer's defaults:** ports named by each step's own input names for now; the entry being worked
on listed in the card's settings, not drawn to every step; settings open on the card; outputs no later step uses
shown as hollow ports.

## D15 · Terminology

**Recommend:** "data model" / "Datenmodell" for ontology, shapes, labels and questions; "AI model" / "KI-Modell"
for LLMs; seed item names follow through a reviewed process change.

## D16 · One component per job

**Recommend the component audit's order:** quick wins first (references and copying, shared diff module, chips and
change rows, tabs, one dialog); then Monaco as the single full-source viewer and editor (text, JSON, Turtle,
Markdown, with its diff view), a light shared renderer for small inline snippets, one annotated-text component
for annotations and evidence, one workflow canvas and card.

## D17 · Unknown AI-model facts warn instead of block

**At stake:** in a fresh project "Put live" is disabled because the AI model's context size is unknown. The only
way out is a reviewed "capability override", merged, then a new Thread (the old one stays pinned and blocked). The
demo projects hid this with seeded overrides (Opus app audit).
**You said:** provider and model facts come from the providers at run time, never from constants
(`rule:discover-provider-facts`, 19 Oct).
**Recommend:** the connector discovers and caches the facts its agents and routes report (as the video helpers
did by reading the installed model catalogue); a fact still unknown shows a warning on the step instead of
blocking it; overrides stay for judgements ("not good enough for reasoning steps here").

## D18 · The Thread is the workplace

**At stake:** one run on one entry took the auditor through six places, none showing the entry with its
annotations or its ABox readably; v1 showed both on one screen.
**Recommend:** the Thread shows each step's result in its own view (annotations in the span view, an ABox as
readable statements with evidence, a model change as a diff with its checks), with links out only for detail.

## D19 · When an MVP counts as done

**At stake:** acceptance ran on prepared instances by agents with terminals, so a fresh instance from the browser
was never tested.
**Recommend:** an MVP is done only when a browser-only walkthrough passes on a fresh instance, run by someone who
didn't build it (plus the terminal steps a real user needs, e.g. installing the connector, written in the guide).

## D20 · Long documents in the annotation view

**At stake:** the restored v1 span view shows every segment of the document, as v1 did. For a 300-segment report
chapter that is a very long scroll to find a few annotations.
**Options:** (a) show all segments, as v1; (b) show only segments that carry annotations, with a "show the whole
text" toggle.
**Recommend (b)** for documents above a few segments; short entries (RG regests) look exactly as in v1 either way.

## D21 · Terminology details (from the "model" sweep)

The sweep (`docs/terminology-model-2026-10-26.md`, package `model-terms`) changed 99 texts. Four details:
1. **"Model version" covers more than the data model.** It versions all project content (Workflows, steps,
   prompts, ontology, shapes), and the provenance panel already calls it "Content version". **Applied
   provisionally:** "content version" / "Inhaltsversion" where the whole project content is meant; "data model
   version" only where it is just ontology, shapes, labels and questions.
2. **Landing tagline** "Model knowledge from your sources…" uses "model" as a verb; the feature title is now
   "Build a data model". **Recommend:** keep the tagline.
3. **Spelling:** the glossary says "Datamodel", the UI and guide "data model". **Recommend:** "data model"
   everywhere; the glossary follows in the glossary pass.
4. **"AI provider" / "KI-Anbieter"** in two error texts (was "model provider"). **Recommend:** keep.
Also proposed, not yet changed: 34 seed item names and descriptions (e.g. "Propose the model change" → "Propose
the data model change") go through a reviewed process change; texts that agents read (MCP tool descriptions,
prompt lines, OpenAPI descriptions) follow in a second pass.

## D22 · Edge cases of "the review makes the proposal" (from D2, as built)

Built on `wt/review-proposal` (provisional). A reviewer found these are decisions, not defects:
1. **The agent step is rerun after its review was already answered:** the new output is proposed only when someone
   answers (or skips) the review again. **Recommend:** a rerun reopens the steps after it, so the review asks again
   automatically (a runner change, with E-02's fork progress work).
2. **The Workflow is left while a review waits:** nothing is proposed. **Recommend:** keep; leaving is neither
   acceptance nor skipping.
3. **Two review steps in a row:** only the first one's answer is proposed; the second one's edits reach later
   steps only. **Recommend:** the last review before the proposal makes the proposal (no seed has two today).
4. **A review is answered again:** a new proposal is made; a redelivered answer is recognised and makes none.
   **Recommend:** keep.

## D23 · ADR-0026 revision 2: every data-model action is a step (from D1)

`docs/adr/0026-reviews-and-server-actions-as-process-steps.md` (Proposed, revision 2). In short: any action that
writes versioned content, changes the state of knowledge data or writes to an outside target is a step: a person
answer for the judgement (approve, send back, scrap, accept, reject), a built-in tool step for the write. One review
step per change set or result, in the producing Thread or a small review Thread. Threads learn outcomes through a
written-once `outcome_notice`. Pages become views; old routes stay as thin adapters through the step, guarded by a
check. No data migration. Slices: 1 (annotation review) built provisionally; 2 (review and merge of model and process
change sets, with ADR-0028) 10–16 days; 3 (accept, release with D4's checks, export, corpus updates) 11–18 days.
**Recommend:** accept revision 2; Q6 a send-back makes the proposal step due again, with the comment as input; Q7 a
release is its own Workflow "Release the knowledge data"; Q8 old write routes stay as thin adapters through the step;
Q9 comments, issues, assignments and settings stay outside steps.

## D24 · ADR-0028: who may merge their own change (from D3)

`docs/adr/0028-who-may-merge-their-own-change.md` (Proposed). A project setting in the permission module, with
history and a reason per change, set by project administrators. The content module sorts each changed item into a
kind by its type and diff (editorial, process, data model, executable, governance, corpus, knowledge data); "minor"
is editorial (only names, descriptions, labels or comments changed). **Recommended defaults:** editorial changes and
corpus updates: the author may merge alone; process changes and accepting knowledge data: alone only while no other
member curates the item; data model, executable and governance changes: alone only while the author is the
project's only member. The merge record names self-merged items and the rule. A typed reason is required when nobody
else approved. **Recommend:** accept with these defaults (Q1–Q5).

## D25 · ADR-0029: the process data model is its own project (from D8)

`docs/adr/0029-the-process-data-model-is-its-own-project.md` (Proposed). A "DMW process model" project holds the
process rules and conventions; the core vocabulary stays in code and is pinned into it from the code release, not
copied; domain projects add reviewed extension terms and propose improvements upward. 3–5 days, after D5 and slice 2.
**Recommend:** accept (Q1–Q3).

## D26 · Does the data model proposal include shapes? (seed audit F07)

**At stake:** the agreed build-out (D8 in v1-workflow-as-processes.md, W-13) proposes module patches, SHACL shapes
and supporting ABox together, with competency questions separately. The library's "Propose the model change"
step forbids shapes ("No shapes") and asks for a competency question instead; a separate "Draft shapes" Workflow
exists and is checked.
**Options:** (a) as agreed: one proposal bundles module patch + shapes + example ABox; questions separately;
(b) keep shapes in their own Workflow, run after the model change.
**Recommend (a):** a class without its shape can't be checked, and SHACL is the main gate; the separate
"Draft shapes" Workflow stays for shapes on their own.

## D27 · Extraction modes that only annotate (seed audit F03)

**At stake:** three Workflows advertised as extraction ("Extract knowledge from the entry" in the library and the
MVP 1 seed, "Extract disclosures" in MVP 2) still produce labelled text spans, not individuals and statements;
only "Extraction: extract instance data" produces real ABox data (W-13: `submit_instance_data`).
**Recommend:** keep the old versions as history, rename any annotation-only one to say what it does, and make the
current extraction Workflows produce instance data with evidence, reviewed in the span and statement views.

## D28 · Equivalent-term check: before or after proposing (seed audit F10)

**At stake:** agreed (D10): compare the PROPOSED term cards with existing ontology terms before proposing, to
catch duplicates early. Built: candidates are ranked against the entry text, and duplicate decisions come after
the change set is proposed.
**Recommend:** as agreed: embed the proposed term cards and compare before proposing; keep the entry-text
candidates as extra context.

## D29 · Trigger coverage on expanded text (seed audit F09)

**At stake:** v1 checked label triggers against the raw and the abbreviation-expanded corpus; the library step
checks only raw text (the tool accepts expanded text, nothing binds it).
**Recommend:** bind the expanded corpus from the existing "Prepare the entry" expansion, so coverage matches v1.

## D30 · Choice controls: native selects or one combobox (component pass, rank 9)

**At stake:** the next component step merges the project picker, the language and theme controls and the version
selector into one `ChoiceField`. The version selector's own listbox has no keyboard focus handling, and its
`disabled` doesn't work.
**Options:** (a) native `<select>` in the top bar, and a combobox only where search is needed (versions);
(b) one styled combobox everywhere, as v1's version picker looked.
**Recommend (a):** native selects are keyboard- and screen-reader-safe for free; the combobox only where a list
is long enough to search.

## D31 · Do arrows between steps show input and output ports? (rank 12)

**At stake:** the workflow canvas and its cards become one component. Your earlier note: "these bugs with the
view of the arrows would be fixed if the arrows actually go to some input field". The graph package (G10) is
building named ports now.
**Recommend:** yes: an arrow ends at the named input it fills, so the shared card owns its ports. This ties rank
12 to the graph package; it starts after G10 is merged.

## D32 · One way to count text positions (rank 13)

**At stake:** the evidence text counts positions by character, while v1's span editor counts JavaScript string
units. Positions disagree on emoji and some rare characters, so a span could land a few characters off.
**Recommend:** one contract, Unicode code points as in the stored data, with tests. The span editor converts at
its edge, and its look stays unchanged.

## D33 · Shared wording for the connector's consent page (rank 14)

**At stake:** the consent page is served by the connector, a separate deployment, so it can't import the app's
components or German texts.
**Options:** (a) local copies of the few consent-card helpers; (b) a small neutral package that both the app and the
connector pin, for the texts and card styles.
**Recommend (b)** once D7's tool review page exists, because the texts must not drift; until then, (a).

## D34 · What the workflow graph shows when it opens (graph review F2)

**At stake:** the agreed design opens the graph fitted but never below 80 % zoom, so names stay readable. In a
Thread's narrow column a long Workflow is then cut off on the right, and you pan to see the rest. The "Fit"
button does the same, so it doesn't show the whole Workflow either.
**Options:** (a) keep the readable opening view and add a separate "Show whole Workflow" button that zooms out
as far as needed; (b) open with the whole Workflow visible, at any zoom; (c) keep it as it is.
**Recommend (a):** names stay readable when you arrive, and the overview is one click away.

## D35 · A fork onto a new corpus version: same position, or same passage? (D6 review)

**At stake:** a Thread can work on one segment of a document, for example its second petition. When it is forked
onto a newer corpus version, it keeps the segment's position (`subentry.2`). If a petition was inserted before
it, `subentry.2` is now a different petition, and nothing warns. A segment that no longer exists is refused.
**Options:** (a) keep the position, but show the old and the new text side by side in the fork dialog and ask
the person to confirm or choose another segment when they differ; (b) keep the position silently, as now;
(c) later, map segments by content across versions in the corpus itself.
**Recommend (a)** now; (c) only if it is needed often.

## D36 · Reruns that start paid agent steps again (D6 review)

**At stake:** rerunning a step reopens every later step. Later agent steps set to start automatically then run
again, which means new paid calls. Steps set to start on request wait.
**Options:** (a) as now, but the rerun button says how many automatic agent steps will run again;
(b) after a rerun, later agent steps always wait for a person to start them.
**Recommend (a):** it keeps the Workflow's own start settings and makes the cost visible before the click.

## D37 · A preview of what a fork keeps (D6 review)

**At stake:** the fork dialog doesn't show which steps the new fork will keep and which will run again; the new
Thread shows it in its progress right after the fork. v1's refactor had a continuation preview.
**Recommend:** add the preview to the dialog, computed by the same planner that makes the fork, so the
two can't differ. After the D6 fixes.

## D38 · Approval inside the Thread, and a tool's code in the PC's own editor (extends D7)

**You said (26 Oct, evening):** make the tool and agent approval "more subtle like in t3 code or any other coding
environment"; open a tool's code "in a proper code view" in a local editor such as VS Code, through the connector.
**Today:** a tool version's first run is refused, and the PC owner approves it on a separate page the connector
serves on this PC. Agent permission requests are answered by the PC's permission profile, without asking.
**Why the separate page exists:** only the PC owner may let code run on their PC. The connector never takes an
approval from the DMW server, so a hacked server or a stolen login can't make a PC run code (security review H-1).
**Proposal:**
1. **In the Thread, like T3:** the step shows one quiet line, "Tool X v3 by Ada wants to run on your PC", with
   **Allow**, **Deny** and **Open code**. The step waits instead of failing, and runs on Allow.
2. **Open code:** the connector writes the tool's exact, checked files into a read-only folder on this PC and
   opens them in the PC's editor (VS Code if installed, else the configured one); against the last approved
   version it opens the diff. The app's own Monaco view stays for people without an editor.
3. **Where the click goes:** either
   (a) from the browser straight to the connector on this PC, never through the server. A browser is linked
   once with a code shown in the connector's window. It looks exactly like T3; the remaining risk is that a
   hacked DMW server could serve a page that clicks Allow for you on a linked browser; or
   (b) the line in the Thread only announces it; Allow is a small desktop notification from the connector
   (Windows notification with Allow / Open code). Just as quiet, and no web page can click it.
4. With D7 (b), tools you wrote or approved, and those of projects you curate, don't ask at all; they show
   as "ran Tool X v3 (yours)".
**Recommend:** 1, 2 and 4, with (a): it is what you asked for, and its risk needs a hacked DMW server plus your
browser open on that PC. Choose (b) if you want the strict lock kept.
**Decided (Johannes, 26 Oct, evening):** (a), plus a setting for how much is asked, in the style of Claude Code's
permission modes: ask for everything, ask only for risky actions, or approve everything. Mirror Claude Code's
modes, its "allow once / always allow / deny" answers and its allow and deny rules per tool.

## Decided on 26 Oct, evening (his words: `sources/johannes-intent-2026-10-26.md`, "Answers to D23–D37")

- **D23:** accepted with Q6–Q9. Q8 is to be read as: migrate properly to the step model, and keep no deprecated
  routes or content beside it. Its exact meaning is being confirmed with him.
- **D24:** the defaults are accepted as defaults. Who may accept which kind of change is configurable in the
  permission system: per person, per group, or by general rules.
- **D25:** accepted. Hard decisions go to him.
- **D26:** accepted. A change to the T-Box always comes with the SHACL shapes it needs. The end result gets a UI,
  UX and backbone review; matters of taste go to him.
- **D27:** accepted, as his intent. Mirror v1's workflows. Semantic labelling and modelling are two different
  kinds of annotation. Modelling produces a self-contained ontology snippet tied back to the source. Tools that
  aren't good enough for the demonstration are removed or rebuilt from v1.
- **D28:** the orchestrator models his intent: compare terms before proposing. The output is reviewed in the real
  app, and the UI is cleared of LLM-isms so that it builds trust.
- **D29:** accepted. Also: the skills that review tools must compare against the spec.
- **D30, D31, D37:** accepted.
- **D32:** one source of truth for text positions, in DMW's Python tooling as a fundamentals module. Both the
  annotation pipelines and the frontend use it.
- **D33:** closed. With D38, approval happens in the Thread. Formats and input/output standards are well
  defined, and the skills for them are short.
- **D34:** the graph scrolls; "Show whole Workflow" is an extra button.
- **D35:** the newest version is used. Older versions appear in the left sidebar as a small expandable note, as
  in v1's entry list, where they can be chosen. Being confirmed with him.
- **D36:** run buttons unlock only when a step's inputs are supplied, or its review is automated. A usage flow
  is being proposed to him.
- **Fork note:** kept steps whose data has changed since show a small note.

## Decided on 26 Oct, late evening: the one-owner audit (`.local/ux-review/one-owner-audit/report.md`)

- **Server limits in the web app:** a `limits` block in the project or session data the app already loads. No
  copies in forms.
- **The corpus converters' shared code:** the server's public corpus interface, which `tools/rg` already imports.
- **Checks:** jscpd is a pinned development tool for a duplicate-code ratchet. Add proven, industry-leading
  code-standard tools where they fit, rather than writing our own checks.

## Decided on 26 Oct, late evening: the import package's questions (F4)

- **Mounting:** amend ADR-0022 so the workspace no longer lists mounted sources, then delete the mount backend.
- **Upload Threads:** each Thread belongs to the person who uploaded. It can be shared. Whoever takes a shared Thread
  holds temporary ownership and writes to that same Thread, so nothing desyncs. Model this on established
  practice.
- **Cloud import:** the default interval is daily.

## Decided on 26 Oct, late evening: shared Threads and the selective gate

- **Shared Threads** (research: `.local/ux-review/shared-thread-ownership/report.md`):
  - Questions 1–6 and 8 are decided as recommended, with two of his conditions. Where in doubt, follow T3 Code's
    more conservative approach. T3 merged guest links on 25 Oct: the owner keeps control, and a guest's message
    waits for the owner's Send or Dismiss. Never break a provider's terms of service.
  - Question 7 (the lease timings and long waits) stays open until it has been explained to him.
- **Q-98** stays open until it has been explained to him.
- **Selective gate** (`.local/wt/gate-speed/.local/phase2/modularity-report.md`): all six accepted.
  - Selection applies to commit and branch checks only; the batch gate stays full.
  - The server is selected at package level.
  - Files that tests read by path count as shared bases.
  - A merge is compared against its merge base.
  - Stale German translations become a ratchet.
  - Type checks and lint run in full for each touched package.

## Decided on 26 Oct, late evening: v1 accounts and MongoDB

- **MongoDB 9.0.4** (current major, supported until 2031), pinned by digest in `versions.toml`. Johannes: "we must strive
  for best security and upgradeability going forward".
- **v1 accounts:** a one-time import, not a priority. A Sol agent's proposal is enough. Carry the passwords over: v2
  verifies v1's Argon2id hashes and rehashes them at first login. The documented route is v1 8.2.1, then an 8.2
  staging restore, then v2's import into 9.0. Touching real v1 data still needs Johannes's go under the
  v1-transition exception.

## Decided on 26 Oct, late evening: helper models and Lords briefs

His words are in `docs/sources/johannes-intent-2026-10-26.md`, section "Astra, Terra, J1–J3 and agency".

- **Astra:** for ideation and creative work. On code it reviews or suggests only where the scope asks for that wider
  perspective. Review overall is Sol 6.1's job, or the latest Sol. Astra may orchestrate a few Sol reviewers,
  supervised by its Opus orchestrator. Passed to OWL-RS, which owns the global Lords rule.
- **Terra:** a small role in mundane video reviews, after a trial: Sol and Terra get the same review, and we compare.
- **J2:** option (a). The duty lines move into the Lords role files, so briefs get shorter. The orchestrator stays in
  control, the duties keep the guidance on owner and level, introspection and raising issues, and DMW may override
  them.
- **J3:** no fixed word count. A Sol research looks for an established report design
  (`.local/ux-review/report-shape/report.md`); its result goes to the Lords orchestrator through OWL-RS.
- **J1:** option (a). Each repo rule lives once in Lords, and Lords writes the tracked `v2/AGENTS.md` view, with its
  evidence comments, for collaborators without Lords. DMW commits what sync reports. Passed to OWL-RS.
  Lords can't render that view yet; it comes in Lords phase 2, about a day plus a review round. Until then (b) holds:
  `v2/AGENTS.md` stays hand-kept, beside the generated untracked rules.
- **Lords memory:** memory gets scopes like rules (long-term and short-term, global, project and repo). This is
  feedback for the next Lords version, through OWL-RS.

## Decided on 26 Oct, near midnight: JD-1 to JD-3 (consolidation report §5)

His words are in `docs/sources/johannes-intent-2026-10-26.md`, section "Docker build cache, JD-1, JD-2, JD-3 and GTA
access". The report is `.local/ux-review/consolidation-2026-10-26/report.md`.

- **Reuse, refined (AGENTS.md `reuse-components`):** large, maintained projects with their own use elsewhere stay
  their own repos and are pinned. Small code only DMW needs moves under DMW, into its proper module, and its copies
  go. "we don't want tech debt".
- **JD-1 (D11), decided (27 Oct):** the processor scripts move into DMW. A pull request that removes them from
  `HisQu/Ontology-Development` goes up only once they are fully incorporated, understood, refactored, and their
  purpose and use for DMW are clear. The facts behind it:
  - `HisQu/Ontology-Development` holds the RG ontology and its docs site, which have their own use, so it stays a
    repo.
  - Its `rg_ontology_processor` is about 1,700 lines of scripts; the guideline branch, unmerged since 25 Sep, has
    about 2,600. Only v1 DMW uses them.
  - The guideline and label parts move into DMW's library as Python tool items, replacing the two JavaScript copies.
    The other scripts stay where they are.
- **JD-2 (Q-98):** whoever can read a library may pin it. Everything pinned into a project is visible to its members;
  a library pinned through another library follows the same rule. Allow-listing projects per library becomes a
  configurable setting of the permission system, off by default. Johannes: "So get on that".
- **JD-3 (D32):** option (a). Python owns the text-position rule and a golden file; the web app keeps a small
  converter that passes the same file.
- **Docker build cache:** pruned once with his go; 8.8 GB freed.
