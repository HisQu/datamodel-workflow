# Frontend batch 2: F11 to F40, plan

Owner: DMW v2 orchestrator. Drafted 2026-10-27, night, by its planning helper on `wt/f19-plan`.
Johannes handed F11 to F40 over for the night and takes no questions until morning
([his words](../sources/johannes-intent-2026-10-27-frontend.md#hand-over-for-the-night-f11-to-f40)).
Sources: [decisions-frontend.md](../decisions-frontend.md) F11 to F40, and the research in
`.local/ux-review/`: `split-brain`, `thread-run-view`, `f11-ontology-subscreens` and
`consolidation-2026-10-26`.

Proposed with this plan: [ADR-0031](../adr/0031-work-happens-in-threads.md) (work happens in
Threads), [ADR-0032](../adr/0032-typed-inputs-and-outputs.md) (typed inputs and outputs),
[ADR-0033](../adr/0033-readable-versions-and-lineage.md) (readable versions), and the WA-10 to
WA-13 rewrite in [web-app.md](../components/web-app.md#proposed-f34-one-workspace-owner-wa-10-to-wa-13).

## 1. Starts right after batch 4 merges

Every package starts tonight. "Provisional" means built only as far as the MVP rows need, with
"built provisionally, awaiting acceptance" in the commit message and the report
(`rule:provisional-builds`).

| # | Package | Tonight | Provisional parts |
|---|---|---|---|
| P0 | Workspace check | all of it, first: it merges within the hour | none |
| P1 | Workspace owner | all of it; its first commit publishes the `useWorkspace()` types, so P2 and P7 can build against them | WA-10's spec text |
| P3 | Work in Threads, server | ADR-0026 slice 2a to 2c (accepted) | ADR-0031 D2 and D5 |
| P4 | Process contract and Workflows page | web lane: F40, F36, F39's tab; server lane: ADR-0032 D1 to D3 and D7 | the server lane |
| P5 | Versions | `version_bump`, the label index, labels on screen, update or derive | all of ADR-0033; no trailers written |
| P6 | One search | many corpora behind `CorpusSearch`, with the engine left open; F20; F38 without vectors | none |
| P7 | Documents and import | F24 now; the import move after P2's `threads.prepare` lands | none |
| P8 | Data model page | F11 as five tabs minus the regest tab, plus the export section in settings | none |
| P9 | People and connectors | F17, F18, F32, F39's model picker, F14's upload and Thread avatars | F17, F18 and F32 decide who may run or approve |
| P2 | Thread view | starts after P1's first commit: preparation (F31), current step (F33 slice 1), F30, F37 | input values on step runs (ADR-0032) |

Small items: **F24** is P7, **F27** is P1, and **F39** and **F40** are P4. **F35** needs no build:
he kept the buttons where they are. **F25** is left out by his decision.

**Waits for him in the morning:**
- the avatar generator (F14), a reuse choice (`rule:reuse-components`);
- the regest tab (F11), which needs Daniel's agreement;
- the search engine (F31), which waits for the benchmark;
- acceptance of the three ADRs and of WA-10 to WA-13.

## 2. Packages

Each package's brief carries `.local/relay2/brief-block.md`. Each package deletes its own rows
from the P0 baseline. Sizes are focused days for one builder, including tests.

**P0 · Workspace check** (0.5 day). *Contract:* WA-13: five rules in the existing
`scripts/check_one_owner.py`, with the baseline in `scripts/one_owner_baseline.toml`, recounted
at its base commit. *Owner:* the gate's one-owner check. *Files:* those two, plus
`server/tests/setup/test_one_owner.py`. *Parallel:* yes. It goes first, so nobody adds sites.

**P1 · Workspace owner** (4 to 5 days, the critical path). *Contract:* WA-10, one owner places
every page. *Owner:* `frontend/src/shell/workspace/`. *Absorbs:* F34, F22, F26, F27, F19's four
sections and Data model rename, and the sidebar-layout preference; SB-01 to SB-07 and SB-09.
*Order:* first. Publish the types first; then the bar and active pane; then the two private
splits and the legacy link translator. The last step drops Reviews, Memories and Data from
the bar, once P3 and P8 have rehomed them. *Files:* `shell/**`, `shared/routing/**`,
`features/threads/beside/**`, `features/threads/page/{ThreadPage,ThreadActions}.tsx` (the
toggles only), `features/sources/document/{DocumentAtVersion,DocumentHeader,SegmentFocus}.tsx`,
the query updater line in `features/reviews/page/ReviewPage.tsx`, and
`features/profile/preferences/`. *ADR:* none. Johannes accepted the contract, and it is
reversible, with no stored data.

**P2 · Thread view: preparation and the current step** (6 to 8 days). *Contract:* WA-11, plus the
accepted F33 layout (R-11, with the step's controls in its own place). *Owner:*
`features/threads/prepare/` (new), `features/threads/page/`, `features/threads/start/`,
`features/threads/hosting/ForkDialog.tsx` and `features/processAuthoring/agent/` (the dialog
goes; callers in other packages switch to `threads.prepare` in their own files). *Absorbs:* F31, F33 slice 1, F30,
F37's and F36's entry points, F21 (the composer lane); SB-08, SB-10 to SB-14, SB-16, SB-20,
SB-22. *Order:* the preparation route after P1's types; the run view after P1 merges, because
both touch `ThreadView.tsx`. The forms read today's metadata (W-4 slots, P-2 parameters) until
P4's `prepare` lands; then they switch to it. The composer lane (`features/threads/composer/**`,
F21: `@` and `/` suggestions) runs in parallel from the start. *ADR:* ADR-0032 for input values
on step runs (provisional).

**P3 · Work in Threads** (server 8 to 12 days, web 4 to 5). *Contract:* ADR-0026 slice 2
(accepted) and ADR-0031. *Owner:* module B process and Threads on the server;
`features/reviews/**`, `features/memories/**`, `features/ontology/proposals/**`,
`features/processAuthoring/**` except `agent/` (the forms become step views),
`features/workflowSaving/**` and
`features/knowledgeData/releases/ReleaseDialog.tsx` on the web. *Absorbs:* F19 (reviews in
Threads, direct edits), F23; SB-17, SB-18, and SB-12's call sites in the forms; slices 2a to 2f. *Order:* the server starts tonight;
the web lane renders review and edit steps in P2's current-step area once it exists. *ADR:*
ADR-0031 (D2, D4 and D5 provisional).

**P4 · Process contract and the Workflows page** (server 3 to 5 days, web 3 to 4). *Contract:*
ADR-0032; F36 (no Library page; steps from pinned libraries listed); F40 (port type and
requiredness visible; a legend drawn by the canvas's own components, R-10); F39 (the
Capabilities tab goes); SB-19; the step form in `WorkflowEditor`'s modal becomes "edit in the
Thread view" (F36, SB-12). *Owner:* module B `content/process/**` and the process service
(server); `features/workflows/**` (web). *Order:* both lanes tonight. Rerouting Open, Edit and
Ask to the Thread view waits for P2's `prepare`. *Parallel:* the seed declarations touch `server/seed/**`,
which U6 also edits, so coordinate with U6 if it runs. *ADR:* ADR-0032 for the server lane.
F40's notation reads existing metadata (`graphPorts.ts`) and waits for nothing.

**P5 · Versions and lineage** (3 to 4 days). *Contract:* ADR-0033. *Owner:* module B
`content/versions/` (new) and the merge intent's labels parameter. *Absorbs:* F29, F33's update
or derive, F28's and F30's version lists. *Order:* tonight. P3's `merge_change_set@1` passes the
labels on; P5 owns the merge-intent signature, P3 only calls it. Labels appear in P2's views
once both have merged. *ADR:* ADR-0033 (provisional; index only, no trailers).

**P6 · One search** (3 to 4 days). *Contract:* one query model (words, scope, filters) over all
corpora or a selection, behind the `CorpusSearch` port, engine-neutral (F31 as the orchestrator
specified). Artifacts are searched by name and text with a type filter, through the same query
model (F38). *Owner:* `server/src/dmw/content/search/**`, the search route, and
`frontend/src/features/search/` (new), one component that P2, P7 and P4 use. *Absorbs:* F31's
search part, F20 (search across selected corpora), F38. *Out:* the engine choice, #177's syntax
and vector search, until the benchmark decision. *ADR:* none now. If the benchmark picks
`mongot`, a Java process, that choice needs an ADR, because it goes against NFR-10 and
`native-low-memory`.

**P7 · Documents and import** (2 to 3 days). *Owner:* `features/sources/**`, except P1's three
document files. *Absorbs:* F24 (the hint opens the panel; the repository link with "Up to
date"; hashes collapsed at the bottom), F20's sidebar part (corpora deselected from preview and
fetching), and the F16 to F34 import move (WA-12, SB-15). **The import transition:** tonight,
batch 4's `ImportDialog` forms move unchanged into the import intent's preparation view.
Start keeps batch 4's module-B calls, then opens the server-created update Thread. The
`ModalShell` goes, and its baseline row too. After ADR-0032, the forms are generated, and the
hand-written fields are deleted. The JSON Lines direct import stays as the step's result until
an explicit import Workflow represents it.

**P8 · The Data model page** (3 to 4 days). *Contract:* F11 by the proposal's candidate A,
"intuitive Design, industry standard way": tabs Model, Instances, Checks, Releases (and Regests
later). Data's content moves in (`features/knowledgeData/**` mounted under the tabs). Settings get
an Export section: the latest release and **Release…**, and a whole-project download once F6's
save point exists. *Owner:* `features/ontology/**` (except `proposals/`, which is P3),
`features/knowledgeData/**` (except `ReleaseDialog`), and `projects/settings/export/` (new).
*Order:* tonight. Deleting the ontology's `beside` mode follows P1's merge.

**P9 · People and connectors** (4 to 6 days). *Absorbs:*
- F17, a "make releases" permission (provisional);
- F18, groups at installation and project level, nested, where a person gets the most any
  membership or group grants (provisional; written into `accounts.md`; ADR-0028 already names
  groups as a source);
- F32, the connector offered at first sign-in, with the glow, plus `ConnectorSetupButton` for
  the model picker (provisional; builds C-A1's decided part; the third bullet reuses ADR-0023's
  key-use grants and adds no new authority);
- F39's model picker: it asks for an unknown context size and saves it as a capability override
  item, reviewed per ADR-0017;
- F14, upload (2 MB, crop) and avatars beside Thread messages, with initials as a placeholder
  until the generator is chosen;
- the `CurationDialog` moved inline.

*Owner:* `server/src/dmw/accounts/**`, `projects/settings/**`, `features/profile/**`,
`features/connectors/**`, and `features/threads/entries/` for the avatar only. *Parallel:* yes.

**Dependencies.**

```mermaid
flowchart LR
  P0[P0 check] --> P1[P1 workspace owner]
  P1 -->|types| P2[P2 Thread view]
  P1 -->|types| P7[P7 Documents and import]
  P2 -->|prepare| P7
  P4s[P4 server contract] -->|prepare, compatible| P2
  P2 -->|current-step area| P3w[P3 web]
  P3s[P3 server] --> P3w
  P3s -->|merge_change_set| P5[P5 versions]
  P1 -->|beside removed| P8[P8 Data model]
  P3w & P8 -->|rehomed| P1z[P1 last step: three sections leave the bar]
  P6[P6 search] --> P2 & P7
```

**Shared files the integrator resolves, never by hand-merging:**
- `schema/openapi.json` and `frontend/src/api/generated/`: regenerate after each merge;
- `translation-sources.de.json`: regenerate;
- the P0 baseline: each package deletes only its own rows;
- `shell/appSections.ts`: owned by P1; others ask P1.

## 3. Decision map

"Ready" means accepted and built normally; "Prov." means built provisionally with the ADR named.

| F | Changes | Owner | State | Pkg |
|---|---|---|---|---|
| F11 | Data page into the Data model page; Export in settings | web ontology, knowledge data | ready (A, by interpretation I-3) | P8 |
| F12, F13, F15, F16 | — | — | built in batch 4; F16's dialog moves (WA-12) | P7 |
| F14 | the avatar generator, upload, Threads | profile, accounts | upload ready; generator waits (Q-1) | P9 |
| F17, F18 | `accounts.md` permissions and groups | A accounts | prov. (`provisional-builds`) | P9 |
| F19 | four sections, Data model; reviews and edits in Threads | shell; B, threads | sections ready; the rest prov. ADR-0031 | P1, P3 |
| F20 | search across corpora; sidebar deselection | content search; web sources | ready | P6, P7 |
| F21 | `@` and `/` in the composer; pinned tool arguments | web composer; B process | suggestions ready; pinning prov. ADR-0032 D5 | P2, P4 |
| F22 | the section bar | shell | ready | P1 |
| F23 | memories as shipped Workflows | threads memories, library | prov. ADR-0031 D5 | P3 |
| F24 | Documents start page and source card | web sources | ready | P7 |
| F25 | — | — | nothing to build | — |
| F26, F27 | the document's split and segment start | shell, web sources | ready | P1 |
| F28 | typed inputs and outputs; start eligibility | B process | prov. ADR-0032 | P4, P2 |
| F29 | semantic version labels | B versions | prov. ADR-0033 | P5 |
| F30 | fresh, continue or branch at start | threads prepare (T-10 exists) | ready | P2 |
| F31 | start in the Thread view; one search | threads prepare; content search | ready; engine waits | P2, P6 |
| F32 | connector onboarding and button | connectors, onboarding | prov. (decides who may run) | P9 |
| F33 | current step first; update or derive | threads page; B versions | slice 1 ready; update or derive prov. ADR-0033 | P2, P5 |
| F34 | WA-1, WA-2, WA-9, the check | shell | ready; spec text prov. | P0, P1 |
| F35 | — | — | nothing to build | — |
| F36 | no Library page; pinned steps listed; one way to open | web workflows; B listing | ready; authoring entry points via P2 | P4 |
| F37 | items made in a Thread | threads prepare | ready; matching prov. ADR-0032 | P2 |
| F38 | artifact search and type filter | content search | ready; vectors out | P6 |
| F39 | the Capabilities tab goes; ask at the picker | web workflows; connectors | ready | P4, P9 |
| F40 | port types, required or optional, legend | web workflows graph | ready | P4 |

## 4. The companion's ADR list, checked

- **F29: keep.** Label storage is permanent once cited. ADR-0033.
- **F19 with F23: keep, as one amendment.** ADR-0026 (accepted) already gives every change set
  a review step and ensures review Threads for manual changes. What is new is D6's pages going,
  the edit itself as a step, and memories in scope. ADR-0031 amends ADR-0026; it also covers
  F36 and F37's "new item is a Thread".
- **F28: keep.** It changes the stored step and Workflow format and the process vocabulary.
  ADR-0032, which also absorbs F21's pinned arguments.
- **P-16: remove.** Johannes approved `derived_from` as a list of exact Workflow versions, and
  `dmwp:derivedFrom`, on 21 Oct (P-18); the code has it (`content/process/workflows.py`,
  `item_triples.py`). What remains is F33's two buttons, which ADR-0033 D4 records.
- **F34: no ADR, only the spec rewrite.** He accepted the contract, it is frontend only, old
  links are translated, and nothing stored changes. The WA-10 to WA-13 text is proposed.
- **Add F17, F18, F32 as provisional builds without ADRs.** Each decides who may run or approve
  something. F18's groups are already a source of grants in accepted ADR-0028; F32's permission
  is ADR-0023's grant.
- **Watch F31:** the engine needs an ADR only if it is `mongot` (Java).

## 5. Interpretations, for the DMW Grilling companion

Each is how the builders proceed tonight unless the companion corrects it from his recorded words.

- **I-1 · Personal memories stay listed in the profile** (WA-8); project memories are reviewed in
  memory Threads. He: "remove the useless Memory page".
- **I-2 · The Threads list groups by kind** (runs, edits, reviews, memories), so small edit Threads
  don't bury runs. He: "threads are the inbox of what's waiting for you".
- **I-3 · F11 uses the proposal's candidate A,** as tabs; no regest tab tonight. He: "intuitive
  Design, industry standard way".
- **I-4 · The morning demo shows import in the Thread view, not batch 4's dialog,** because F34 is
  newer: "nothing starts in a modal it all starts in the thread view". F16 said he wanted "to
  continue on this form"; the form's fields are kept, inside the Thread view.
- **I-5 · The split question.** When the split is closed: "Open in split view?" (F31). When it is
  open: the other pane is replaced without asking, unless it holds an unsaved draft. He: "we can
  replace with simple modal in case split view replacements are in order".
- **I-6 · The sidebar layout choice** (F34) is "a sidebar in each pane" or "only the active pane's
  sidebar".
- **I-7 · The project content as a whole gets its own semantic version too, from 1.0.0**
  (corrected by the companion from his words: "We should assign initial version on first project
  start at 1.0.0 for all things"). A prompt change is proposed as minor, with the hint "major if
  it changes what the step does"; that reading is ours.
- **I-8 · A model's unknown context size is saved as a capability override item, reviewed**
  (ADR-0017). He: "saves the answer as a reviewed project setting".
- **I-9 · Steps and resources are reached from the Workflow view's resources panel** (F36). He:
  "Resources also should be accessible from within the workflows".
- **I-10 · Routes move to `/data-model`, with redirects from `/ontology`.** Code names stay, as
  WA-7 did for Documents.

## 6. Questions only Johannes can answer (morning)

1. **Accept ADR-0031, ADR-0032 and ADR-0033, and the WA-10 to WA-13 text?** Recommended: yes, as
   drafted. Each is built provisionally tonight.
2. **The avatar generator (F14):** (a) copy Zebratlas's 72-line generator into DMW's `ui/`
   (recommended: small and dependency-free); (b) share it as a package both apps pin; (c) write
   DMW's own.
3. **The regest tab (F11):** may Daniel's script run, pinned, as a bridge until the native view
   exists? This needs Daniel's agreement too.
4. **ADR-0033's reading of prompt changes (I-7):** proposed as minor, with the hint "major if it
   changes what the step does"? (The content as a whole gets its own version, from his words.)
