# Intent map: Johannes's intent, screen by screen

Owner: the frontend companion (DMW Grilling). The companion records here and doesn't design. Each line points to its
record in [decisions-frontend.md](decisions-frontend.md), which links his verbatim words in `sources/`. Where this map
and his words differ, his words win; report the difference to the companion.

**How to use it.**
- A brief names its sections on a "Surface intent: IM-…" line (`template.dmw-brief`). Before building or reviewing,
  read [IM-RULES](#im-rules--standing-rules-for-every-screen) and those sections.
- A report or review gives a **surface verdict**:
  - Does the whole screen still meet its section?
  - Does a second component do the same job?
  - Does anything still point at a replaced entry?
- **Open** points are his to decide. Build on one reading only after asking him through the orchestrator.
  Before listing a point as open, the keeper checks his recorded words and v1 for an answer.
- **Status words:**
  - *decided* and *passed on* are his decisions, with the orchestrator.
  - *withdrawn* and *superseded* items are left out, unless a later item points back to them.

**Sections:**
[IM-RULES](#im-rules--standing-rules-for-every-screen) ·
[IM-SHELL](#im-shell--top-bar-navigation-tabs-help) ·
[IM-THREADS](#im-threads--the-runs-sidebar-and-the-runs-page) ·
[IM-THREAD](#im-thread--the-run-view-starting-steps-chat-hosting) ·
[IM-WORKFLOW-LISTS](#im-workflow-lists--lists-and-choosers-of-workflows-and-items) ·
[IM-WORKFLOW-EDITOR](#im-workflow-editor--the-workflow-graph-its-legend-and-editing) ·
[IM-DOCUMENTS](#im-documents--documents-corpora-the-regest-search-import) ·
[IM-DATA-MODEL](#im-data-model--the-data-model-page) ·
[IM-CONNECTORS](#im-connectors--the-connector-and-the-connectors-page) ·
[IM-ACCOUNT](#im-account--profile-preferences-memories) ·
[IM-PROJECTS](#im-projects--projects-settings-members-permissions) ·
[IM-DEPLOY](#im-deploy--the-demo-and-the-deployed-server)

## IM-RULES · Standing rules for every screen

- **Named references.** Where he names a product as a screen's reference, do what it does unless he says otherwise.
  Without direction, follow the field's leading practice (Lords `follow-industry-practice`). Where v1 did it better,
  reuse v1 ([F35](decisions-frontend.md#f35--v1s-random-previous-and-next-buttons), [F77](decisions-frontend.md#f77--the-data-model-page-one-level-v1s-layout-real-versions), [F88](decisions-frontend.md#f88--the-regest-list-doesnt-show-which-regests-are-already-annotated-or-modelled), [F94](decisions-frontend.md#f94--the-regest-viewer-on-the-document-page-wired-as-agreed-but-not-the-intended-design)).
- **Principles** ([P-A to P-K](decisions-frontend.md#principles-and-lessons-from-the-28-oct-review-f78-to-f83-for-the-orchestrator)):
  - **P-A, P-K:** one shared part per job, used everywhere. Sweep for a second component before building one.
  - **P-B:** actions, not dead displays. Something unavailable says why, and where it can be done.
  - **P-C:** what's needed now first; details on demand; explanations on hover or focus.
  - **P-D:** compact option cards. Settings are declared in one place.
  - **P-E:** one name for one thing everywhere.
  - **P-F:** written for historians. Internal names, IDs and test labels never reach the screen; the console stays a
    backup.
  - **P-G:** data lives with its owner. Memories are personal ([F83](decisions-frontend.md#f83--memories-as-project-data-beside-skills-and-tools-and-shareable-withdrawn-28-oct)).
  - **P-H:** UI code sorted by meaning, short files, less of it.
  - **P-I:** a screen is accepted against his intent, not only against its function. It leads the focus and answers
    questions without extra reading.
  - **P-J:** the demo shows DMW as decided, or says where it doesn't.
- **Work happens in Runs.** Starting work opens the Run view, never a modal ([F31](decisions-frontend.md#f31--starting-work-opens-the-thread-view-not-a-modal-form), [F34](decisions-frontend.md#f34--one-top-bar-sidebars-beneath-it-and-no-private-navigation)). Every change to
  content is a step in a Run ([ADR-0031](adr/0031-work-happens-in-threads.md) D1).
- **Naming** ([F129](decisions-frontend.md#f129--naming-a-workflows-run-is-a-run-in-german-a-durchlauf), ADR-0041, 30 Oct): "Workflow" is the template; a run of it is a **Run**, in German a
  **Durchlauf** ("i like Durchlauf in german more"). A screen never says "Thread"; the code name `thread` stays.
  Section IDs IM-THREADS and IM-THREAD keep their IDs.
- **Actions are buttons; links only navigate** ([F48](decisions-frontend.md#f48--actions-are-buttons-not-text-links)).
- **One page frame; width follows the content** ([F80](decisions-frontend.md#f80--ui-split-brain-pages-built-one-by-one-instead-of-from-shared-parts)):
  - categories are form, list, and full-width workspace;
  - Runs, the graph, Documents and the Data model take the full width;
  - the width scales down with the window;
  - a Run takes the width its content needs (29 Oct, [F116](decisions-frontend.md#f116--edit-a-workflow-two-buttons-not-a-choice-in-a-thread-view-29-oct)).
- **Readable versions:** release numbers, never hashes, UUIDs or URNs on screen ([F29](decisions-frontend.md#f29--versions-people-can-read-semantic-versions-aware-of-their-changes),
  [ADR-0033](adr/0033-readable-versions-and-lineage.md), [F92](decisions-frontend.md#f92--the-demos-rg-holds-361-documents-not-the-corpus-its-version-is-a-raw-id), [F94](decisions-frontend.md#f94--the-regest-viewer-on-the-document-page-wired-as-agreed-but-not-the-intended-design)).
- **Labels:**
  - the standard's own term first, plain DMW words only where no standard exists;
  - hints are subtle, on hover or focus, the same everywhere;
  - labels are served from the data model (V23 in the [vocabulary section](decisions-frontend.md#vocabulary-rework-dmw-process-v1-to-v6-27-and-28-oct)).
- **Names:** "DMW process ontology" (V18). "Model" always says which: LLM or data model.
- **No filler on screen:** no explanatory paragraphs, eyebrow labels or repeated text (Lords UI rule).

## IM-SHELL · Top bar, navigation, tabs, help

**Reference:** VS Code, for tabs and docking ([F90](decisions-frontend.md#f90--tabs-and-docking-like-vs-code-instead-of-two-panes)).
- **Sections.** Four: Documents, Runs, Workflows, Data model. There are no Memories, Reviews or Library pages
  ([F19](decisions-frontend.md#f19--four-pages-documents-threads-workflows-ontology-or-datamodel), [F36](decisions-frontend.md#f36--the-library-steps-fewer-categories-and-one-way-to-open-a-step)).
- **Top bar** ([F34](decisions-frontend.md#f34--one-top-bar-sidebars-beneath-it-and-no-private-navigation), [F65](decisions-frontend.md#f65--the-top-bar-sections-that-read-as-one-centred), [F66](decisions-frontend.md#f66--the-avatar-without-a-square-frame)):
  - fixed and full width, with the sidebars beneath it;
  - the first row is slim: title, project and pinned Threads inbox (with both inbox badges) left; the existing controls right;
  - the prominent tab band replaces the centred sections ([F128](decisions-frontend.md#f128--the-tabs-become-the-top-bar-30-oct));
  - each group's “+” opens a new-tab page with New Thread and the four section choices; “⌄” offers New Thread,
    Documents, Workflows, Data model and Recently closed, opening in that group;
  - each tab shows its kind icon and title; the active tab joins its content. Recently closed routes are saved with
    the layout. State marks and detailed hover content follow SH-1b after W-22;
  - the avatar has no frame and opens the profile menu ([F14](decisions-frontend.md#f14--avatars-generated-uploadable-shown-in-threads)).
- **Tabs and docking.** Tabs as in VS Code, with one router per tab, one history and one docking component
  ([ADR-0039](adr/0039-work-tabs-a-router-per-tab-one-docking-component.md), [F90](decisions-frontend.md#f90--tabs-and-docking-like-vs-code-instead-of-two-panes)). They replace the two panes. What
  the pane rules wanted carries over:
  - the active place is clear ([F22](decisions-frontend.md#f22--split-view-one-section-bar-on-top-decided-by-delegation));
  - each part scrolls on its own ([F45](decisions-frontend.md#f45--split-view-each-pane-scrolls-on-its-own));
  - closing keeps the active one ([F53](decisions-frontend.md#f53--closing-the-split-keeps-the-active-pane));
  - questions have buttons named for what they do, and × cancels ([F42](decisions-frontend.md#f42--the-split-question-buttons-that-say-what-they-do-and--cancels)).
  - Tabs settle F22's L/R marks and F42's split question: "Yes done!" (answered 29 Oct, `sources/johannes-intent-2026-10-26.md:1534`).
- **Help.** A "?" menu to the left of Profile: help for this page, the guide, the glossary, and "Report a problem"
  ([F7](decisions-frontend.md#f7--help-inside-the-app), [F13](decisions-frontend.md#f13--report-a-problem-in-the-help-menu)).
- **A way back.** A consistent one, in a fixed place at the top left ([F87](decisions-frontend.md#f87--no-way-back-from-the-profile-pages)).
- **The top bar is the tab strip** ([F128](decisions-frontend.md#f128--the-tabs-become-the-top-bar-30-oct), 30 Oct, SH-1; SH-1a built):
  - "+ ⌄" opens a tab of any kind; plain "+" opens the new-tab page; the runs inbox is a pinned tab;
  - each tab shows its kind, its state mark (running, waits for you, failed) and a hover card;
  - with split docking groups: a slim row 1 (project menu, runs inbox, help, account), and each group's tab strip
    as the prominent row 2, with its own "+ ⌄".
- **Tab titles** name what the tab shows: the Run's title, "Workflow: …", the document's key. Three tabs all
  reading "Threads" ([F116](decisions-frontend.md#f116--edit-a-workflow-two-buttons-not-a-choice-in-a-thread-view-29-oct)) is a defect (settled by the orchestrator (practice), 29 Oct, reversible).
- **After a new build,** the app says so; the user doesn't have to find the reload ([F89](decisions-frontend.md#f89--the-servers-answer-could-not-be-read-when-opening-a-new-or-live-thread)).

**Journeys:**
- switch sections;
- open a new tab with “+”, choose its section, and reopen a closed tab in either group;
- open the pinned Threads inbox;
- open two things side by side and drag a tab;
- go back from a profile page;
- open help for the current page;
- report a problem.

## IM-THREADS · The Runs sidebar and the Runs page

**Reference: T3 Code.** "just do what t3 code does in the absence of better direction for threads"
([29 Oct](sources/johannes-intent-2026-10-27-frontend.md#the-deployed-demo-29-oct-the-threads-page-new-thread-and-the-workflow-lists-f107-to-f111)). Also: "mirror the behaviour of the threads getting sorted and being pinnable in the sidebar
like in t3 code on the left by category" (`sources/johannes-intent-2026-10-26.md:789`); "we already agreed we take T3
as the reference for the behavior" (`sources/johannes-intent-2026-10-27-frontend.md:935`).
- **Organising.** Organisation and filtering live in the sidebar, by category: pinned, active, working, snoozed,
  settled ([F44](decisions-frontend.md#f44--settle-and-snooze-threads-as-in-t3-code), [F108](decisions-frontend.md#f108--the-threads-page-is-an-inbox-page-beside-the-sidebar-not-t3-codes-sidebar) 29 Oct).
- **Shared** is a category in the sidebar, as Settled is ([F109](decisions-frontend.md#f109--shared-is-a-filter-it-could-be-a-sidebar-category-like-settled), 29 Oct).
- **Only what still matters waits.** The inbox never fills with out-of-date offers ([F142](decisions-frontend.md#f142--every-dmw-library-release-leaves-another-pin-the-dmw-library-waiting-2-nov), 2 Nov). A newer DMW library
  is applied with the redeployment, with no approval waiting: "that should have been done with the redeployment
  automatically" ([F144](decisions-frontend.md#f144--tests-and-checks-never-touch-the-production-server-enforced-2-nov), 2 Nov). A change a person makes in the app stays reviewed: "that should be obvious".
- **Settle, snooze and wake** as in T3 Code ([F44](decisions-frontend.md#f44--settle-and-snooze-threads-as-in-t3-code), [F69](decisions-frontend.md#f69--the-more-menu-go-offline-agent-answers-every-message-and-close-go)):
  - settling replaces Close;
  - a snoozed Run shows a "Woke" badge when it wakes;
  - the auto-settle time is a user setting.
- **State names and when they show** as in T3 Code's sidebar ([F54](decisions-frontend.md#f54--thread-states-named-as-in-t3-code); 4 Nov 23:33 "Thts not the T3 way"): Freigabe (Approval), Eingabe (Input), Arbeitet (Working), Fehlgeschlagen (Failed), Aufgewacht (Woke), and Fertig (Done) only until the Run is seen. A quiet, seen Run shows no label, only its age. Checked against T3's source (upstream a21d7887, `SidebarThreadRow.tsx`, `Sidebar.logic.ts`).
- **One row per piece of work** (4 Nov 23:04): "the sidebar for all my concerns shoudl jsut be in sections for runs,
  one run is one thread like in t3 code, we don't dublicate jobs". A review, knowledge data or proposal that belongs
  to a Run is that Run's row, never a second card. Something no Run belongs to is a row of its own in the same style.
  "Geteilt" is collapsed by default ("so you can focus on your own threads (runs) by default").
- **Rows.** Small buttons clear of the title, and renaming ([F68](decisions-frontend.md#f68--threads-list-smaller-row-buttons-and-renaming)).
- **No overview page beside the sidebar,** and so no "Zuletzt übernommen" (recently merged) section: "I am not sure
  why there even is any such overview page on the threads page with these things … at all" ([F108](decisions-frontend.md#f108--the-threads-page-is-an-inbox-page-beside-the-sidebar-not-t3-codes-sidebar); settled with
  "The sidebar IS the Inbox", `sources/johannes-intent-2026-10-26.md:1526`).
- **New run,** at the top left of the sidebar, is the main entry ([F107](decisions-frontend.md#f107--the-new-thread-button-is-gone), 29 Oct). It is never hidden without
  saying why. In the read-only DMW core, the Runs area says why nothing starts there and where it can (P-B; "for
  now just read only", [F107 addendum](decisions-frontend.md#f107-addendum--the-dmw-core-read-only-for-now-editable-by-administrators-later)).
- **Choosing a Workflow** for a new Run keeps you in the Run view ([F110](decisions-frontend.md#f110--einen-workflow-wählen-leaves-the-thread-view), 29 Oct). There is one entry
  function for starting a Run.
- **The sidebar is the inbox:** "The sidebar IS the Inbox" (ADR-0031 D4, answered 29 Oct, `sources/johannes-intent-2026-10-26.md:1526`).
  - Reviews waiting for you show in the sidebar's Input group.
  - There is no separate inbox page, and the Reviews page is gone.

**Journeys:**
- start a new Run from the sidebar;
- start the first Run in an empty project;
- find a Run someone shared;
- pin, snooze, settle and rename;
- answer a review waiting for you.

## IM-THREAD · The Run view: starting, steps, chat, hosting

**Reference:**
- T3 Code: one continuous Run (D18, `sources/johannes-intent-2026-10-26.md:141`); the LLM dropdown with stars
  ([F106](decisions-frontend.md#f106--an-agent-step-shows-no-model-choice-the-ontology-generated-input-cards-dont-carry-it)); selecting text adds it as context ([F96](decisions-frontend.md#f96--work-directly-on-what-the-agents-made-select-it-ask-about-it-or-edit-it-then-save-or-discard)).
- Jupyter notebooks, for running steps ([F100](decisions-frontend.md#f100--the-steps-the-current-one-open-the-rest-collapsed-run-step-by-step-like-a-notebook)).

**Starting**
- Starting work opens the Run view beside the work. There is no form in front, and the title is generated and can
  be renamed ([F31](decisions-frontend.md#f31--starting-work-opens-the-thread-view-not-a-modal-form), [F34](decisions-frontend.md#f34--one-top-bar-sidebars-beneath-it-and-no-private-navigation)).
- **Which Workflows are offered:**
  - only those whose inputs fit the context; the start form is generated from those inputs ([F28](decisions-frontend.md#f28--starting-a-workflow-inputs-decide-what-can-start-and-the-form-follows-them),
    [ADR-0032](adr/0032-typed-inputs-and-outputs.md));
  - started from a document, only Workflows whose first step consumes a document; each card says what it takes.
    Still not built on 29 Oct: the chooser lists every Workflow ([F123](decisions-frontend.md#f123--the-arbeit-starten-chooser-decided-on-27-and-28-oct-still-not-met-29-oct));
  - "New …" offers the Workflows that make that kind of item, by agent or by hand (ADR-0031 D3, [F37](decisions-frontend.md#f37--making-a-prompt-or-another-item-is-a-thread-by-agent-or-by-hand)).
- **Choosing a Workflow:**
  - the Workflow carries into the Run ([F52](decisions-frontend.md#f52--run-this-workflow-carries-the-workflow-into-the-thread));
  - choosing one closes the list and moves the focus to its inputs ([F98](decisions-frontend.md#f98--choosing-a-workflow-closes-the-list-and-moves-the-focus-to-its-inputs)).
- **Switching Workflow at any step** ("really important", [F126](decisions-frontend.md#f126--at-any-step-of-a-thread-switch-to-another-workflow-fed-by-the-outputs-so-far-29-oct), 29 Oct): choose a different Workflow, fed by the
  outputs so far. The Run shows which Workflows are compatible, which of their inputs are missing, and which outputs
  exist. Easy to understand and guiding.
- **Parallel steps** run as sub-runs, shown the way T3 Code shows subagents, with a path at the top from project to
  run to sub-run; unblocking is easy ([F130](decisions-frontend.md#f130--parallel-steps-as-sub-runs-as-t3-code-shows-subagents), 30 Oct).
- **Waiting:** "communicate clearly what things are waiting for" ([F133](decisions-frontend.md#f133--say-what-is-waiting-permissions-that-dont-block-a-better-permissions-page), 30 Oct).
- **The run graph and the Workflow graph** are distinct, so it is obvious which one you are in; the run graph can
  show earlier runs ([F131](decisions-frontend.md#f131--the-run-graph-and-the-workflow-graph-are-told-apart), 30 Oct, VA-06). The Run's graph is findable from the Run and named as the Run's, not a
  small "Graph" button ([F149](decisions-frontend.md#f149--the-run-graph-is-found-and-named-as-the-runs), 2 Nov).
- **The modelling Workflows** follow `docs/workflow-intent.md` and the agreed `docs/workflow-design-proposal.md`
  section 0 (2 Nov): agents read raw text, and expanded abbreviations serve only the embedding ([F146](decisions-frontend.md#f146--expanded-abbreviations-serve-the-embedding-only)); annotation gets
  few-shot retrieval through the same example sub-Workflow as modelling ([F147](decisions-frontend.md#f147--annotation-gets-few-shot-retrieval-through-the-same-example-sub-workflow-as-modelling)); the seed holds no old recorded runs
  ([F150](decisions-frontend.md#f150--the-seed-holds-no-old-recorded-runs)).
- **Inputs:**
  - inputs are asked at the step that needs them; a person may give a required input there (W-7 option B, [F99](decisions-frontend.md#f99--inputs-not-always-documents-and-asked-where-the-step-needs-them));
  - Start never looks possible while an input the first step needs is missing, and says what to do ([F101](decisions-frontend.md#f101--the-step-reads-the-threads-subject-but-the-thread-binds-none-start-without-a-required-input)).
    Inputs a later step needs don't block Start; they are asked at that step (W-7 option B, accepted by him
    27 Oct; [F99](decisions-frontend.md#f99--inputs-not-always-documents-and-asked-where-the-step-needs-them)).
- **Starting from a document with earlier runs:** start fresh, or resume at a step, as a tree ([F30](decisions-frontend.md#f30--starting-from-a-document-that-already-has-runs-fresh-or-resume-as-a-tree)).

**Running**
- **The current step:**
  - comes first, open, with prefilled input cards; the other steps are collapsed ([F33](decisions-frontend.md#f33--the-thread-view-of-a-running-workflow-the-current-step-first), [F56](decisions-frontend.md#f56--the-current-step-generated-input-cards-prefilled), [F100](decisions-frontend.md#f100--the-steps-the-current-one-open-the-rest-collapsed-run-step-by-step-like-a-notebook));
  - you can run one step, run to here, or run all ([F100](decisions-frontend.md#f100--the-steps-the-current-one-open-the-rest-collapsed-run-step-by-step-like-a-notebook)).
  - **Nothing runs by itself.** The person picks a step; only its dependencies run on their own, and only those
    whose inputs are all filled; one with an open input stops and asks. A per-Run "Stop before agent steps" switch
    stops agent steps to show their filled inputs and prompt first (O4, decided 3 Nov 00:27,
    [proposal 0.8](workflow-design-proposal.md), "His answers").
- **An agent step shows what it runs with:** its prompt template is an input, with its placeholders and their filled
  values, not behind "Technical"; its tools, skills and LLM route show with their defaults. Changing any of them in a
  Run is a recorded step edit, and the Run derives. When the Run is saved as a derived Workflow, each filled input is
  either kept as default or left open, the person's choice ("it needs to be configurable if they are kept as defaults
  or stay open not just always become defaults", 09:37); left open may mean the step asks a person ("Leave open could
  also be human input at that step", 09:40).
- **Term addresses are never dead links:** a term's IRI links to DMW's own term card when DMW knows the term, and is
  plain text otherwise; "we should not assume things that aren't there yet" ([F165](decisions-frontend.md#f165--a-register-form-that-matches-a-taxonomy-concept-means-reuse-in-the-new-structure), 4 Nov).
- **Tool time limits** stop a silent tool, not a slow one; a tool reporting progress runs on, and a person can extend
  the limit from the step; the detail view shows "Zeitlimit …" ([F166](decisions-frontend.md#f166--tool-time-limits-stop-silent-tools-not-slow-ones), 4 Nov).
- **Moving through the Run page:** a link says where it leads ("Zum aktuellen Schritt ↓"); a jump moves focus to the
  target and highlights it; an open tab offers to reload after a deploy; a journey check walks the Run ([F164](decisions-frontend.md#f164--links-in-the-run-log-move-the-reader-without-saying-where-focus-and-movement-were-never-tested)).
- **For the demo (Daniel, 4 Nov):** no "Review öffnen" link on step outputs, the Run's review step is the way in; the
  Run shows the triples a change set models, readably; "belegt in" names the document and part, never addresses
  ([F163](decisions-frontend.md#f163--daniels-demo-feedback-on-the-full-run-page-4-nov)).
- **The header:** one level, with nothing crucial under More ([F67](decisions-frontend.md#f67--the-thread-view-round-3)).
- **A review is a step of its Run** and opens there, never as a separate page (ADR-0031 D4). It says why it exists,
  what changes in readable terms, and what is asked of the person. It fits the change: a small one shows the obvious
  first, not the whole review apparatus ("the page overkill for this step … it hide the obvious", [F143](decisions-frontend.md#f143--a-review-opens-as-a-separate-page-without-its-run-or-its-reason-2-nov), 2 Nov).
  It opens on what is reviewed; each word has one meaning ("Prüfung" is not both review and checks); each fact is said
  once; empty sections go; only the checks that bear on the change show ([F145](decisions-frontend.md#f145--the-review-page-content-first-one-meaning-per-word-nothing-repeated-no-empty-boxes), 2 Nov).
  - **Every review can simply be approved and done;** talking with the agent is an option on it, never a
    requirement (O1, 3 Nov). All reviews share one common review part (the reviewed input, the comment and the Talk
    option), and each kind adds only its own decisions ("modular abuild and not throw away", 00:49; built as the E2
    follow-up, 3 Nov 09:06).
  - **A check that cannot run says why,** names the owner layer of the cause, and offers that fix as the next
    action (a Workflow edit, an administrator setting, back to the producing step, Talk, or "Improve this
    process"). Acknowledging is the last, recorded way through: "we need to avoid the human jsut being stuck" (O5,
    3 Nov). A merge with no check run is refused.
- **Every part a prompt fills itself** (corpus description, guideline, label list, entries, examples) is an
  expandable input before the step runs, changeable for this Run, and visible in the run graph ([F148](decisions-frontend.md#f148--the-filled-prompt-and-its-parts-are-visible-and-changeable-before-a-step-runs), 2 Nov).
  Parts filled from a project setting (guideline, label list, corpus description) are step inputs that default to
  the project's setting (Q1 = A, 3 Nov 09:06). Order: the value picked for the Run, then the project's setting, then
  the Workflow's fixed default; a default can itself be "the project's setting" ("Defaults don't overrule project
  settings. Defaults can be that it is a project setting", 09:40; ADR-0032 amendment 2).
  - **Parts built by tools from the ontology (the guideline first) rebuild by themselves** with the ontology change,
    in the same change set, as in v1; never a stale card asking for a manual rebuild ("its no agent eunning and just
    tooling, why was that not done like in v1 … update all the parts that depend on ontology together", 09:42).
- **What the Run shows:**
  - the Workflow instance with every input it runs with, the guideline included ([F103](decisions-frontend.md#f103--the-thread-as-a-workflow-instance-which-inputs-it-runs-with-including-the-guideline)). The guideline is one of
    the Run's inputs, prefilled from the project's binding with that source named (ADR-0032 D4), and changeable
    per Run like any input (settled by the orchestrator (practice), 29 Oct, reversible);
  - nothing twice between the log and the step card ([F104](decisions-frontend.md#f104--the-same-annotations-twice-the-guideline-not-visible-and-nobody-tried-the-runs)).
- **The chat** is for working with the agent ([F70](decisions-frontend.md#f70--the-chat-is-for-working-with-the-agent)):
  - "@" inserts context, "/" inserts skills and prompts;
  - people are reached through person steps, with no free chat.
- **What the agents made:**
  - select it to reference it in the chat, or edit it in place, then Save or Discard ([F96](decisions-frontend.md#f96--work-directly-on-what-the-agents-made-select-it-ask-about-it-or-edit-it-then-save-or-discard));
  - a "talk with agent" step after any review step feeds the changes and a prompt back to the same agent thread
    ([F105](decisions-frontend.md#f105--rerun-a-step-with-feedback-keeping-its-context)). "To the same agent thread" is his intent, restated with the LLM answer ("context handoff for the same
    thread", `sources/johannes-intent-2026-10-26.md:1528`); a step's isolation yields to it. How is the orchestrator's design.
- **Where it runs:**
  - your own Run runs on its own ("Runs on … Change"); someone else's needs Take over, or Fork ([F55](decisions-frontend.md#f55--going-live-happens-on-its-own), [F58](decisions-frontend.md#f58--fork-with-githubs-fork-icon));
  - without an agent, a connect button, not a message ([F32](decisions-frontend.md#f32--the-connector-onboarding-a-visible-state-and-cloud-models-only-with-permission), [F67](decisions-frontend.md#f67--the-thread-view-round-3));
  - **the LLM is chosen per Run,** from a dropdown with starred models. It carries through the agent steps, with
    the context handed on in the same Run. Only where that isn't possible is it chosen per step. Steps and
    reviews hit the cache ([F106](decisions-frontend.md#f106--an-agent-step-shows-no-model-choice-the-ontology-generated-input-cards-dont-carry-it); answered 29 Oct, `sources/johannes-intent-2026-10-26.md:1528`).
- **Search:** the entry picker uses the one shared search ([F102](decisions-frontend.md#f102--the-entry-picker-doesnt-find-what-documents-shows-a-second-separate-search)).
- **Editing an item in a Run:** the Run view is filled by the edit page, with no "Wie" choice before it ([F116](decisions-frontend.md#f116--edit-a-workflow-two-buttons-not-a-choice-in-a-thread-view-29-oct),
  29 Oct; ADR-0031 D2).

**Journeys:**
- start a Run from a document;
- from New run, choose a Workflow;
- give a missing input at its step;
- run a step, run to here, run all;
- select an annotation and ask the agent about it;
- edit it, then save or discard;
- change the LLM;
- rerun with feedback;
- take over or fork.

## IM-WORKFLOW-LISTS · Lists and choosers of Workflows and items

**Reference:** "some better industry standard way for ordering and organizing" ([F97](decisions-frontend.md#f97--the-workflow-list-grouped-with-favourites-and-clear-about-parts-basis-and-project)).
- **The grouping.** Grouped, with favourites (stars), and marks for parts of other Workflows, the DMW basis and the
  project ([F97](decisions-frontend.md#f97--the-workflow-list-grouped-with-favourites-and-clear-about-parts-basis-and-project)). His two groups are DMW's ("supplied by the DMW and … used for DMW internal stuff") and the
  project's ("for the Project", [F111](decisions-frontend.md#f111--the-grouped-workflow-list-with-favourites-exists-in-one-of-two-lists)); the built ones (favourites, project, DMW basis, parts) match them.
  Two groups and a star are not yet his "proper grouping and organization": the DMW basis is one long list ([F123](decisions-frontend.md#f123--the-arbeit-starten-chooser-decided-on-27-and-28-oct-still-not-met-29-oct),
  29 Oct).
- **One design for every list of Workflows:** the Workflows sidebar and the chooser in the Run view ([F111](decisions-frontend.md#f111--the-grouped-workflow-list-with-favourites-exists-in-one-of-two-lists),
  29 Oct).
- **Where items live:**
  - there is no Library page; steps and resources are seen from the Workflows, those of pinned libraries included
    ([F36](decisions-frontend.md#f36--the-library-steps-fewer-categories-and-one-way-to-open-a-step));
  - project items live in their project, and the DMW basis is inherited ([F63](decisions-frontend.md#f63--project-specific-tooling-lives-in-its-project-the-dmw-basis-is-inherited-and-swappable)).
- **Making an item** opens a Run, by agent or by hand ([F37](decisions-frontend.md#f37--making-a-prompt-or-another-item-is-a-thread-by-agent-or-by-hand)). Artifacts get a search and a type filter ([F38](decisions-frontend.md#f38--artifacts-search-and-filter-by-type)),
  in one place: the existing "Find an artifact" in the Workflow view's context panel gets the type filter, so there is
  one artifact search (settled by the orchestrator (practice), 29 Oct, corrected; reversible).
- **Offering steps for an item:** only the steps whose input fits it, the most specific first ([F116](decisions-frontend.md#f116--edit-a-workflow-two-buttons-not-a-choice-in-a-thread-view-29-oct), 29 Oct;
  ADR-0032 D7; [ADR-0038](adr/0038-items-are-kinds-of-items.md)).

**Journeys:**
- find a Workflow in the sidebar and in the chooser, with the same groups in both;
- star one;
- open a part;
- make a new item.

## IM-WORKFLOW-EDITOR · The Workflow graph, its legend and editing

- **Viewing first.** Every card has an Edit for that one element ([F51](decisions-frontend.md#f51--the-workflow-graph-view-first-edit-on-every-card-opens-a-thread)).
- **The Workflow graph is told apart from the run graph,** so it is obvious which one you are in ([F131](decisions-frontend.md#f131--the-run-graph-and-the-workflow-graph-are-told-apart), 30 Oct).
- **Edit is two buttons** ([F116](decisions-frontend.md#f116--edit-a-workflow-two-buttons-not-a-choice-in-a-thread-view-29-oct), 29 Oct):
  - **"Bearbeiten …"** fills the Run view with the edit page: the native graph editor, with Save in the button's
    place. The edit step is recorded for provenance (ADR-0031 D2, ADR-0032 D12).
  - **"Bearbeiten im Thread"** opens a Run with the Workflow preselected as the input, and offers the fitting
    steps, the most specific first.
- **The native editor** ([F113](decisions-frontend.md#f113--edit-workflow-should-open-a-native-graph-editor-with-type-checked-connections), 29 Oct):
  - add nodes chosen from the steps;
  - connect them where the output and input types match, in DMW's vocabulary;
  - a mismatch doesn't connect.
- **Ports:** they carry types; required is solid, optional dotted ([F40](decisions-frontend.md#f40--the-workflow-graph-typed-ports-required-or-optional-and-a-clear-legend)).
- **The legend** ([F60](decisions-frontend.md#f60--a-shorter-legend), [F112](decisions-frontend.md#f112--the-expandable-legend-is-useless-the-marks-were-never-explained-to-him) 29 Oct):
  - short, each mark said once;
  - each meaning shown with its mark;
  - the step-kind icons included.
- **Cards** ([F61](decisions-frontend.md#f61--card-kinds-in-the-graph-three-step-kinds-one-typed-input-card), [F95](decisions-frontend.md#f95--the-modelling-workflow-is-hard-to-follow-and-its-answers-arent-on-screen)):
  - three step kinds (person, agent, tool), told apart by icon and colour, without a "definition" prefix ("Then
    fix that :)", [F95](decisions-frontend.md#f95--the-modelling-workflow-is-hard-to-follow-and-its-answers-arent-on-screen)); V4's "step definition" is the class's label where terms are shown, not a card's;
  - a sub-workflow is a collapsible group;
  - one typed input card;
  - steps that run only on request read as optional.
- **Review steps are steps of the Workflow** ([F95](decisions-frontend.md#f95--the-modelling-workflow-is-hard-to-follow-and-its-answers-arent-on-screen); answered 29 Oct, as v1 did it, `sources/johannes-intent-2026-10-26.md:1530`):
  - they are done by an agent or by hand, and saved after each;
  - they loop until the review is complete;
  - merging into the data model is the modelling Workflow's final step.
- **Layout:** a vertical layout ([F59](decisions-frontend.md#f59--a-vertical-layout-for-workflow-graphs)) and the density ([F76](decisions-frontend.md#f76--view-density-owned-by-the-view-default-in-preferences)) follow one rule: the view owns them, and their
  defaults are in the preferences (settled by the orchestrator (practice), 29 Oct, reversible).
- **Saving a change to a Workflow** offers two named buttons: update it, or derive a new one ([F33](decisions-frontend.md#f33--the-thread-view-of-a-running-workflow-the-current-step-first)).
- **Labels and fields** come from the process ontology (V1, V4, V22).

**Journeys:**
- open a Workflow and read it with the legend;
- Bearbeiten: add a step, connect two ports that fit, see a mismatch refused, save;
- Bearbeiten im Thread;
- edit one card.

## IM-DOCUMENTS · Documents, corpora, the regest, search, import

**Reference:**
- v1: its annotation view, its random, previous and next buttons, and its regest list with status ([F35](decisions-frontend.md#f35--v1s-random-previous-and-next-buttons), [F88](decisions-frontend.md#f88--the-regest-list-doesnt-show-which-regests-are-already-annotated-or-modelled),
  [F94](decisions-frontend.md#f94--the-regest-viewer-on-the-document-page-wired-as-agreed-but-not-the-intended-design)).
- Daniel's regest viewer, as the inspiration for DMW's own regest view, never a page in a frame ([F94](decisions-frontend.md#f94--the-regest-viewer-on-the-document-page-wired-as-agreed-but-not-the-intended-design)).
- Simeon's search ([F88](decisions-frontend.md#f88--the-regest-list-doesnt-show-which-regests-are-already-annotated-or-modelled)).

**The page**
- **Name and corpora:** the section is called Documents ([F3](decisions-frontend.md#f3--the-name-of-the-quellen-section)). Several corpora can be deselected ([F20](decisions-frontend.md#f20--several-corpora-on-the-documents-page)).
- **Start page and sidebar** ([F24](decisions-frontend.md#f24--the-documents-start-page-and-the-source-card), [F35](decisions-frontend.md#f35--v1s-random-previous-and-next-buttons), [F41](decisions-frontend.md#f41--previous-random-and-next-at-the-very-top-of-the-documents-sidebar)):
  - the source card shows the repository as a link;
  - previous, random and next sit at the very top of the sidebar;
  - the corpus card is compact: its metadata folds behind a small arrow right of the corpus name ([F137](decisions-frontend.md#f137--the-corpus-card-is-too-big-metadata-folded-behind-a-small-arrow), 2 Nov);
  - the sidebar can be resized horizontally ([F138](decisions-frontend.md#f138--a-resizable-sidebar), 2 Nov);
  - keys show in the corpus's short or long form, by a toggle, from the forms the corpus declares; RG's "3/134" for
    10300134, also for corpora already imported ([F136](decisions-frontend.md#f136--show-keys-in-a-corpuss-short-or-long-form-with-a-toggle), 2 Nov).
- **Navigation inside a document:**
  - no breadcrumb for now ([F25](decisions-frontend.md#f25--a-way-back-to-the-documents-overview-left-out-for-now));
  - no second split inside the document ([F26](decisions-frontend.md#f26--no-second-split-inside-the-document-use-the-split-view));
  - a focused segment has one set of buttons ([F27](decisions-frontend.md#f27--a-focused-segment-one-set-of-buttons)).

**Search**
- One search, MongoDB Search by default ([ADR-0034](adr/0034-one-search-mongodb-search-by-default.md), [F31](decisions-frontend.md#f31--starting-work-opens-the-thread-view-not-a-modal-form)).
  One smart field in the sidebar, for keys, references and text; not two ([F135](decisions-frontend.md#f135--one-smart-search-field-instead-of-two), 2 Nov).
- "Up to par with industry standards", focused on the user (2 Nov):
  - a hit shows the document's full key ([F139](decisions-frontend.md#f139--a-hit-shows-the-documents-full-key));
  - clicking a hit opens the whole document following Content opens: a new tab by default, or in place of the page; explicit Open beside stays beside ([F140](decisions-frontend.md#f140--a-hit-opens-the-whole-document-in-a-new-tab), [Johannes, 5 Nov 17:51](sources/johannes-intent-2026-10-27-frontend.md));
  - the filter is at least as capable as Simeon's branch, can limit the search to a kind of segment such as the head,
    and its label chooser lists the options before anything is typed ([F141](decisions-frontend.md#f141--the-filter-as-capable-as-simeons-a-segment-scope-and-a-label-chooser-that-shows-its-options)).
- It runs over all corpora or a selection ([F20](decisions-frontend.md#f20--several-corpora-on-the-documents-page)).
- It carries filters: status (raw, annotated, modelled), type and corpus ([F91](decisions-frontend.md#f91--the-demo-runs-the-light-search-the-search-should-carry-the-filters)).

**The regest**
- **The list shows what is attached,** and can be filtered by it, kept agnostic through the process ontology ([F88](decisions-frontend.md#f88--the-regest-list-doesnt-show-which-regests-are-already-annotated-or-modelled)).
- **The regest viewer is on this page;** its ontology links open beside it ([F64](decisions-frontend.md#f64--the-regest-viewer-belongs-fully-in-the-documents-page), [F75](decisions-frontend.md#f75--ontology-references-open-beside-the-regest-viewer)).
- **The regest page's layout** (O-1) is reopened as a UI/UX critique loop: the most digestible, condensed,
  non-redundant presentation, and a reusable component for similar views elsewhere. His "two blocks linked both
  ways" is the starting proposal, not a decision ([F134](decisions-frontend.md#f134--the-regest-page-reopened-as-a-critique-loop), 30 Oct).
- **What the regest shows** ([F94](decisions-frontend.md#f94--the-regest-viewer-on-the-document-page-wired-as-agreed-but-not-the-intended-design); restated 29 Oct, `sources/johannes-intent-2026-10-26.md:1532`: "WE DISCUSSED THIS ALREADY"):
  - DMW's own regest view, inspired by Daniel's; nobody wanted Daniel's page in a frame;
  - DMW's own design, with labels, not IDs, URNs or hashes;
  - annotations shown just like in v1, directly on the Documents page, from what the data model links to the
    document.
- **Daniel's numbered line bars, the view built from the TTL alone, the candidate TBox beside the ABox** (5 Nov,
  [sources/johannes-intent-2026-10-27-frontend.md](sources/johannes-intent-2026-10-27-frontend.md), 16:39–16:54):
  "Daniels regest viewer still looks superior to what we have in the DMW now should be sth we need to focus on";
  "the view should be ttl agnostic, the spans and whole view should work purely on the ttl"; "why not present the
  merge set for tbox alongside the abox in the regestviewer?". Built in DMW's own view (F94), not as his page.
- **Annotations:** select one to ask about it, or edit it and save ([F96](decisions-frontend.md#f96--work-directly-on-what-the-agents-made-select-it-ask-about-it-or-edit-it-then-save-or-discard)).
- **One owner of instance data** (module D), two lenses. Documents is the per-document lens: a document's annotations
  and statements, linked through the data model ([F94](decisions-frontend.md#f94--the-regest-viewer-on-the-document-page-wired-as-agreed-but-not-the-intended-design)). The Data model page is the overview lens. Neither repeats
  the other (settled by the orchestrator (practice), 29 Oct, reversible).

**Import**
- One "Importieren", Local or Cloud. It is a lean form in the Run view that runs the import Workflow ([F4](decisions-frontend.md#f4--the-setup-card-on-quellen-import-local-or-cloud-workspace-elsewhere), [F16](decisions-frontend.md#f16--the-import-dialog-a-lean-form-that-runs-the-import-workflow),
  I-4).
- Writing back is a switch, off by default ([F8](decisions-frontend.md#f8--writing-corrections-back-to-a-cloud-source)).

**Journeys:**
- open a document from the sidebar;
- step with previous, random and next;
- search with filters;
- see an annotated regest's labels;
- select an annotation and ask about it;
- open a term beside it;
- import a corpus.

## IM-DATA-MODEL · The Data model page

**Reference:** v1's Data model page, "just like the old one" ([F77](decisions-frontend.md#f77--the-data-model-page-one-level-v1s-layout-real-versions)); OWL's own labels (V23).
- **The page** ([F19](decisions-frontend.md#f19--four-pages-documents-threads-workflows-ontology-or-datamodel), [F11](decisions-frontend.md#f11--no-data-tab-the-data-lives-under-the-ontology-page), [F64](decisions-frontend.md#f64--the-regest-viewer-belongs-fully-in-the-documents-page), [F77](decisions-frontend.md#f77--the-data-model-page-one-level-v1s-layout-real-versions)):
  - called Data model (Datenmodell);
  - no Data tab and no Regests tab;
  - one navigation level, a tree that fills the page with the details beside it, and release numbers.
- **Releasing** ([F2](decisions-frontend.md#f2--releasing-and-exporting-move-to-the-ontology-page), [F17](decisions-frontend.md#f17--a-permission-of-its-own-for-releases), V14):
  - release and export are a button on this page, with their own permission;
  - only he releases the process ontology; later, through a release Workflow (V14, R1 (b), 28 Oct, night). That
    later answer supersedes V16's "the release run in a Thread" for now; V16's checks still run as a Run.
- **The process ontology** ([F73](decisions-frontend.md#f73--the-dmw-project-is-realized-its-own-data-model-the-process-vocabulary), V15):
  - the DMW project carries it, every term labelled in English and German with a definition, updated with the update
    button;
  - there are no deprecated terms.
- **Checks:** reasoning runs before the shapes and competency questions, in an OWL 2 profile the user can set ([F72](decisions-frontend.md#f72--reasoning-before-shapes-and-competency-questions)).
  The profile is a project setting, because it is a property of the ontology; the reasoner stays swappable by
  configuration (V17) (settled by the orchestrator (practice), 29 Oct, reversible).
- **The overview lens of instance data:** classes, checks, and instance counts that link to their documents. The
  per-document view is on Documents. The orchestrator answers his questions on checks and Instances directly
  (settled by the orchestrator (practice), 29 Oct, reversible).
- **The slice** of a Workflow's run can be browsed beside the full ontology, with Turtle to view and edit ([F95](decisions-frontend.md#f95--the-modelling-workflow-is-hard-to-follow-and-its-answers-arent-on-screen)).
- **Projects:**
  - a project's namespaces are a project setting (M-1, M-2);
  - standard ontologies are pinned from the web (M-5);
  - modules that change together live in one project (M-6, provisional until Daniel answers).
- **The core** is read-only for now; later, administrators develop it ([F107 addendum](decisions-frontend.md#f107-addendum--the-dmw-core-read-only-for-now-editable-by-administrators-later)).

**Journeys:**
- browse the tree and open a term;
- open a run's slice beside the full ontology;
- view the Turtle;
- release, as an administrator.

## IM-CONNECTORS · The connector and the Connectors page

**Reference:** T3 Code, one card per provider ([F49](decisions-frontend.md#f49--connectors-shown-per-provider-as-in-t3-code)); Tailscale as the bar to beat, "even simpler than that"
([F47](decisions-frontend.md#f47--getting-the-connector-as-simple-as-possible)).
- **Getting the connector:**
  - a downloadable installer, no console, unsigned for now; the copied command is only a backup ([F47](decisions-frontend.md#f47--getting-the-connector-as-simple-as-possible), P-F);
  - the first sign-in offers it ([F32](decisions-frontend.md#f32--the-connector-onboarding-a-visible-state-and-cloud-models-only-with-permission)).
- **The page** ([F46](decisions-frontend.md#f46--the-connectors-page-leads-with-set-up-my-pc), [F85](decisions-frontend.md#f85--set-up-on-this-pc-does-nothing-a-fundamental-flaw-in-the-connect-design), [F49](decisions-frontend.md#f49--connectors-shown-per-provider-as-in-t3-code), [F78](decisions-frontend.md#f78--the-connectors-page-text-written-for-developers-test-names-a-pc-list-he-doesnt-need), [F86](decisions-frontend.md#f86--the-new-demos-connectors-page-two-pcs-he-doesnt-have-and-ready-for-an-agent-that-isnt)):
  - "Set up my PC" leads; the live connection decides what it does, otherwise "Get the connector";
  - one condensed card per provider;
  - product names;
  - this PC first, other PCs second;
  - no badge claims more than is true.
- **The connector is agnostic of tooling:** it mainly provides the LLM support and the sandbox; new library tools
  never need a new connector ("The connector needs to be agnostic for any tooling", 3 Nov 09:02).
- **Pairing** writes the configuration and starts the connector ([F57](decisions-frontend.md#f57--the-connector-flow-and-the-demos-revoked-connectors)). A tray icon keeps it in the user's control
  ([F50](decisions-frontend.md#f50--the-connector-in-the-tray-always-visible-in-the-users-control)).
- **Your own Claude Code and Codex** are found and offered, never downloaded again ([F117](decisions-frontend.md#f117--the-connector-offers-to-download-claude-code-he-already-has-29-oct), 29 Oct).
- **"One click to connect":** after pairing, the connector runs and connects by itself. There is no console step
  in the main path. The console is a backup whose command works ([F118](decisions-frontend.md#f118--after-pairing-the-connector-doesnt-start-and-the-console-backup-isnt-found-29-oct), 29 Oct).
- **Signing in an agent** from the web page: "Auf <PC> anmelden" goes through the PC's own page first; he asks why
  not directly ([F122](decisions-frontend.md#f122--auf-khaleesi-anmelden-opens-the-pcs-own-page-first-why-not-sign-in-directly-29-oct), 29 Oct, open).
- **Fewer clicks:** the walk from install to an agent's login felt like "way more clicks necessary than i would
  expectt for some parts" ([F122](decisions-frontend.md#f122--auf-khaleesi-anmelden-opens-the-pcs-own-page-first-why-not-sign-in-directly-29-oct)): seven, three of them confirming the same pairing.
- **Server keys:** a field says what it accepts before it refuses; the route name rejected spaces with only the
  browser's "format" message ([F124](decisions-frontend.md#f124--adding-a-server-key-routenname-refuses-spaces-without-saying-which-format-29-oct), 29 Oct, open).
- **Choosing a model:**
  - while nothing is connected, every model picker offers to connect;
  - cloud models without a connector need an administrator's permission ([F32](decisions-frontend.md#f32--the-connector-onboarding-a-visible-state-and-cloud-models-only-with-permission)).
- **Capabilities:** fetched from the providers; an unknown context size is asked where the model is picked ([F39](decisions-frontend.md#f39--model-capabilities-fetched-kept-with-the-models-and-a-connect-button)).

**Journeys:**
- first sign-in, install, pair; your own Claude Code and Codex are found; first agent turn;
- see which PC you are on.

## IM-ACCOUNT · Profile, preferences, memories

- **The profile area** ([F79](decisions-frontend.md#f79--the-profile-area-the-menu-and-the-page-tabs-disagree-and-memories-sit-there-unexplained), [F87](decisions-frontend.md#f87--no-way-back-from-the-profile-pages)):
  - the avatar menu and the profile tabs are one list, with the same names;
  - a way back at the top left.
- **The picture** is generated, or uploaded up to 2 MB, and has no square frame ([F14](decisions-frontend.md#f14--avatars-generated-uploadable-shown-in-threads), [F66](decisions-frontend.md#f66--the-avatar-without-a-square-frame)). Uploading works on the
  server ([F114](decisions-frontend.md#f114--setting-a-profile-picture-fails-on-the-server-for-any-picture), 29 Oct).
- **Preferences** ([F71](decisions-frontend.md#f71--user-settings-as-short-option-cards), [F81](decisions-frontend.md#f81--personal-preferences-as-compact-option-cards-not-radio-lists-with-paragraphs), [F34](decisions-frontend.md#f34--one-top-bar-sidebars-beneath-it-and-no-private-navigation), [F69](decisions-frontend.md#f69--the-more-menu-go-offline-agent-answers-every-message-and-close-go), [F75](decisions-frontend.md#f75--ontology-references-open-beside-the-regest-viewer), [F76](decisions-frontend.md#f76--view-density-owned-by-the-view-default-in-preferences), [F59](decisions-frontend.md#f59--a-vertical-layout-for-workflow-graphs)):
  - short option cards, with hints on hover;
  - the sidebar layout, language, theme, auto-settle time, the split choice, the default density and the graph
    direction.
- **The Account page** offers actions, not dead displays ([F82](decisions-frontend.md#f82--the-account-page-actions-instead-of-dead-displays)).
  - Its order: the account, then the preferences.
  - The connections come last, condensed to one line per service with its action ([F119](decisions-frontend.md#f119--the-account-page-preferences-higher-connections-condensed-at-the-bottom-29-oct), 29 Oct).
- **Memories are personal only** ([F83](decisions-frontend.md#f83--memories-as-project-data-beside-skills-and-tools-and-shareable-withdrawn-28-oct); J-01 (a), answered 29 Oct, `sources/johannes-intent-2026-10-26.md:1420`,
  `:1437`):
  - there are no project-wide memories; project knowledge goes into reviewed items, skills or artifacts;
  - existing project memories are offered to their authors;
  - a person manages their own memories completely, deleting included;
  - "Clean up memories", for administrators, only handles former members' memories and bulk clean-up.
- **Whether agents may save memories** is one personal setting with three values, with "also a switch in the
  personal settings" ([F132](decisions-frontend.md#f132--saving-memories-one-personal-setting-and-a-switch-for-it), 30 Oct, D-4).

**Journeys:**
- set a picture;
- change the language, theme and auto-settle time;
- find my memories;
- go back.

## IM-PROJECTS · Projects, settings, members, permissions

- **The project menu** holds managing and creating projects. Settings have their own page, reached from the project
  menu "as proposed" ([F1](decisions-frontend.md#f1--where-manage-projects-lives)): the proposal's menu layout is accepted.
- **The DMW core** is greyed out, for administrators, and protected ([F62](decisions-frontend.md#f62--the-dmw-core-project-is-protected-greyed-out-and-for-administrators),
  [ADR-0037](adr/0037-the-dmw-library-is-part-of-dmw.md) D5). It is read-only for now; administrators develop it later
  ([F107 addendum](decisions-frontend.md#f107-addendum--the-dmw-core-read-only-for-now-editable-by-administrators-later)).
- **A project's own items** live in it. The DMW basis is inherited by default, shown, and swappable ([F63](decisions-frontend.md#f63--project-specific-tooling-lives-in-its-project-the-dmw-basis-is-inherited-and-swappable)).
  There is no "RG library" project; a library project holds only what several projects share. Built on 29 Oct
  (`e3c404cb`); live with the morning update's fresh RG load ([F120](decisions-frontend.md#f120--rg-library-on-the-server-f63-built-tonight-not-yet-deployed-29-oct)).
  A library pin move that only changes the ontology is applied automatically and announced to the project
  (3 Nov 09:06, "I take all the recommendations here").
- **Permissions** ([F10](decisions-frontend.md#f10--permissions-on-screen), [F17](decisions-frontend.md#f17--a-permission-of-its-own-for-releases), [F18](decisions-frontend.md#f18--permission-groups)):
  - split as GitHub and GitLab do: the installation sets defaults and limits, each project chooses within them, and
    each person decides for their own PC;
  - a release permission;
  - project permissions decide who may take over a waiting request, so nobody is blocked; becoming curator is
    easy ([F133](decisions-frontend.md#f133--say-what-is-waiting-permissions-that-dont-block-a-better-permissions-page), 30 Oct);
  - the permissions page is improved in an implementer↔critic loop: admin-friendly, a default group for new users,
    invitations that carry a preset role ([F133](decisions-frontend.md#f133--say-what-is-waiting-permissions-that-dont-block-a-better-permissions-page), 30 Oct);
  - adding people to a project and giving them roles, findable by an administrator; for the demo, the server's
    previous accounts are in RG ([F127](decisions-frontend.md#f127--the-servers-other-accounts-arent-members-of-rg-29-oct), 29 Oct);
  - groups: installation-level groups given access to particular projects, like GitHub's organisation teams on
    repositories (settled by the orchestrator (practice), 29 Oct, reversible);
  - groups as permission sets, ordered in one list per scope, at least as good as Discord's and simpler; the fewer
    actions the better; invitations from a group need no approval; asking for access is one mechanism with one
    switch; a project may switch an included group's permissions on or off there (accepted by Johannes, 1 Nov,
    permissions revision 3; accounts.md "Groups as permission sets").
- **Members** ([F12](decisions-frontend.md#f12--the-last-project-administrators-controls-are-greyed-out), [F15](decisions-frontend.md#f15--adding-members-one-field-with-suggestions)):
  - the last administrator's controls are greyed out, with the reason;
  - one member field, with suggestions.
- **ResearchSpace:** one per installation; each project switches publishing on ([F5](decisions-frontend.md#f5--a-researchspace-for-the-project-started-from-its-settings)).
- **Deleting a project:** for administrators, in a danger zone of its settings. The button is red, and the
  administrator types the project's name once more before deleting. The DMW core can't be deleted ([F121](decisions-frontend.md#f121--deleting-a-project-a-danger-zone-for-administrators-29-oct), 29 Oct).
- **Backup and write-back** ([F6](decisions-frontend.md#f6--backing-up-a-project-to-the-owners-git-account), [F8](decisions-frontend.md#f8--writing-corrections-back-to-a-cloud-source); J-02 (a), 29 Oct, `sources/johannes-intent-2026-10-26.md:1421`):
  - the MVP builds the download only: anyone who reads a project downloads its whole Git as one bundle, Settings ›
    General › Export › "The whole project" ("Download only (Recommended)", 2 Nov, `sources/johannes-intent-2026-10-26.md:2349`);
  - the push-only copy to the owner's own account is designed in and built after the MVP;
  - writing corrections back to a cloud source follows after the MVP.
- **Namespaces** are a project setting (M-1, M-2).

**Open**
- M-6: the one project for FCO and RGO is read as RG. Not a conflict: it waits for Daniel's answer (he asks him on
  29 Oct).

**Journeys:**
- switch projects;
- open the project settings;
- add a member;
- give a group a role;
- open the DMW core as an administrator and see why nothing can start there.

## IM-DEPLOY · The demo and the deployed server

- **Showing DMW as decided** (P-J, [F86](decisions-frontend.md#f86--the-new-demos-connectors-page-two-pcs-he-doesnt-have-and-ready-for-an-agent-that-isnt), [F91](decisions-frontend.md#f91--the-demo-runs-the-light-search-the-search-should-carry-the-filters), [F92](decisions-frontend.md#f92--the-demos-rg-holds-361-documents-not-the-corpus-its-version-is-a-raw-id)):
  - the full search and the full corpus;
  - no test-made PCs.
- **What the server holds:** "the full version with just the RG project and the DMW project"
  (`sources/johannes-intent-2026-10-26.md:1406`, [F115](decisions-frontend.md#f115--the-server-has-only-the-dmw-project-rg-was-never-loaded) 29 Oct).
- **Connectors:** people install their own and use the server ([F93](decisions-frontend.md#f93--a-full-demo-on-the-server-tomorrow-how-to-set-it-up)).
- **What a deploy is accepted on** (the orchestrator, 29 Oct):
  - checks run on the deployed build, its CSP included ([F114](decisions-frontend.md#f114--setting-a-profile-picture-fails-on-the-server-for-any-picture));
  - acceptance includes loading the projects (runbook D-7);
  - a journey walk on the deployed build.
- **Production stays clean, enforced:** no test, check or agent run writes to the production server or its database,
  and acceptance walks leave no clutter there ([F144](decisions-frontend.md#f144--tests-and-checks-never-touch-the-production-server-enforced-2-nov), 2 Nov).
  - every service a feature needs runs on the server: adding a server key failed because the server's GTA could
    not start ([F125](decisions-frontend.md#f125--adding-a-server-key-fails-the-servers-gta-could-not-be-started-29-oct), 29 Oct, his priority before the next update).

**Journeys:**
- sign in on the server as a fictional user;
- open RG;
- walk every section's journeys above;
- set a picture.
